"""
tests/test_consolidated_option_c.py
===================================
Suíte de verificação completa da Opção C Consolidada & Revisada:
  1. Filtro de decks e heróis adultos legais em Classic Constructed (CC);
  2. Resolução única de dano no HeadlessSelfPlayLoop / GameSimulator (sem duplo desconto);
  3. Interface Única de Decisão (Observation, Action, Decision) nas 5 fases (M, B, P, D, ARS);
  4. Rede Neural Pointer v3 (Action-In-Input Scoring sobre K ações legais, zero colisão mode=27);
  5. Single-Tree IS-MCTS (OpenSpiel is_mcts.cc) com availability_count, inversão de sinal 2P e cache obs.cache_key();
  6. Resampling de Information State em CC com deduplicação de 3 cópias e Pitch Stack Tracking;
  7. Relatório de Coaching / Blunder Contrafactual para o time e SPRT Pareado.
"""

import os
import random
import tempfile
from pathlib import Path

import numpy as np
import pytest
import torch

from ai.env.decision import (
    ACT_PLAY_ATTACK,
    ACT_BLOCK,
    ACT_PITCH,
    ACT_ARSENAL,
    ACT_PASS,
    ZONE_HERO,
    ZONE_HAND,
    OWNER_SELF,
    OWNER_OPP,
    build_observation,
    build_decision,
)
from ai.experience_collector import ReplayBuffer
from ai.model import FaBCardTransformerNetwork, FaBPolicyValueNetwork
from ai.game_simulator import GameSimulator
from ai.mcts.state import ImmutableGameState
from ai.mcts.node import MCTSNode
from ai.mcts.world_generator import resample_from_infostate
from ai.mcts.ismcts import ISMCTSEngine
from ai.blunder_reviewer import generate_tactical_coaching_report
from ai.training.headless_env import HeadlessSelfPlayLoop
from ai.training.orchestrator import GPUTrainingOrchestrator
from config.settings import SETTINGS, PROJECT_ROOT
from deck_manager.repository import list_cc_legal_decks, CC_LIVING_LEGENDS_SET
from scripts.benchmark_sprt import compute_sprt


def test_cc_legal_decks_filter():
    """Garante que o filtro CC exclui heróis banidos/Living Legend e prioriza formato CC."""
    assert "chane" in CC_LIVING_LEGENDS_SET
    assert "starvo" in CC_LIVING_LEGENDS_SET
    cc_decks = list_cc_legal_decks()
    assert isinstance(cc_decks, list)
    assert len(cc_decks) >= 1


def test_headless_single_damage_and_pass_block():
    """
    Garante que declarar um ataque com resolve_combat_heuristically=False não desconta HP duas vezes,
    e que tanto o bloqueio parcial quanto o pass_block na Fase B aplicam o dano exato uma única vez.
    """
    initial_state = ImmutableGameState({
        "playerHealth": 40,
        "opponentHealth": 40,
        "playerAP": 1,
        "playerResources": (3, 0),
        "playerHand": (
            {"cardNumber": "command_and_conquer_red", "name": "command_and_conquer_red", "cost": 2, "power": 6, "defense": 3, "pitch": 1},
        ),
        "opponentHand": (
            {"cardNumber": "sink_below_red", "name": "sink_below_red", "cost": 0, "power": 0, "defense": 4, "pitch": 1},
        ),
        "turnPhase": "M",
        "activeChainLink": ImmutableGameState({}),
    })

    atk_action = {
        "type": "hand",
        "name": "command_and_conquer_red",
        "cardNumber": "command_and_conquer_red",
        "slot_idx": 0,
        "mode": 27,
        "cost": 2,
        "power": 6,
        "has_go_again": False,
    }

    # 1. Declaração do ataque sem resolução heurística prematura
    after_declare, _ = GameSimulator.simulate_step(
        initial_state,
        atk_action,
        with_vector=False,
        resolve_combat_heuristically=False,
    )
    assert after_declare.get("opponentHealth") == 40
    assert after_declare.get("activeChainLink", {}).get("totalPower") == 6

    # 2. Caso A: Defensor bloqueia com 2 de defesa -> deve sofrer exatamente 6 - 2 = 4 de dano (HP 40 -> 36)
    def_state = after_declare.replace(
        playerHealth=40,
        opponentHealth=40,
        playerHand=({"cardNumber": "ironrot_helm", "name": "ironrot_helm", "defense": 2},),
        turnPhase="B",
    )
    after_block = GameSimulator.simulate_defense(
        def_state,
        {"type": "block", "name": "ironrot_helm", "defense": 2, "cards": [{"cardNumber": "ironrot_helm", "defense": 2}]},
    )
    assert after_block.get("playerHealth") == 36

    # 3. Caso B: Defensor escolhe passar (absorver dano) -> deve sofrer exatamente 6 de dano (HP 40 -> 34)
    after_pass = GameSimulator.simulate_defense(
        def_state,
        {"type": "pass_priority", "name": "pass_priority", "mode": 99},
    )
    assert after_pass.get("playerHealth") == 34


def test_unified_decision_api_and_no_mode27_collision():
    """
    Garante que a interface Decision codifica Herói Próprio e Herói Oponente como tokens,
    preenche vec[29:64] e mapeia múltiplas cartas da mão com mode=27 para token_idx distintos.
    """
    state = {
        "playerHero": "kassai_of_the_golden_sand",
        "opponentHero": "bravo_showstopper",
        "playerHealth": 38,
        "opponentHealth": 32,
        "opponentHandCount": 4,
        "opponentDeckCount": 45,
        "playerAP": 1,
        "playerResources": [2, 0],
        "turnPhase": "M",
        "turnNo": 3,
        "playerHand": [
            {"cardNumber": "ravenous_rabble_red", "name": "ravenous_rabble_red", "power": 4, "cost": 0, "pitch": 1, "action": 27},
            {"cardNumber": "scar_for_a_scar_red", "name": "scar_for_a_scar_red", "power": 4, "cost": 0, "pitch": 1, "action": 27},
            {"cardNumber": "enlightened_strike_red", "name": "enlightened_strike_red", "power": 5, "cost": 0, "pitch": 1, "action": 27},
        ],
    }

    candidates = [
        {"type": "hand", "slot_idx": 0, "name": "ravenous_rabble_red", "mode": 27, "power": 4, "cost": 0, "pitch": 1, "has_go_again": True, "score": 8.0},
        {"type": "hand", "slot_idx": 1, "name": "scar_for_a_scar_red", "mode": 27, "power": 4, "cost": 0, "pitch": 1, "has_go_again": True, "score": 11.0},
        {"type": "hand", "slot_idx": 2, "name": "enlightened_strike_red", "mode": 27, "power": 5, "cost": 0, "pitch": 1, "has_go_again": False, "score": 6.0},
    ]

    decision = build_decision(state, candidates=candidates, phase="M")
    obs = decision.obs

    # Heróis nos tokens 0 e 1 (Bug B3 corrigido)
    assert obs.token_zones[0] == ZONE_HERO and obs.token_owners[0] == OWNER_SELF
    assert obs.token_zones[1] == ZONE_HERO and obs.token_owners[1] == OWNER_OPP
    assert obs.token_card_ids[0] > 0 and obs.token_card_ids[1] > 0

    # vec[29:64] populado com Information State do oponente
    assert np.any(obs.global_vec[29:64] != 0.0)
    assert np.isclose(obs.global_vec[29], 4.0 / 8.0)
    assert np.isclose(obs.global_vec[30], 45.0 / 60.0)

    # Três cartas com mode=27 apontam para token_idx distintos (2, 3, 4) + 1 ação PASS (-1)
    assert len(decision.legal_actions) == 4
    token_indices = [a.token_idx for a in decision.legal_actions]
    assert token_indices == [2, 3, 4, -1]

    # Distribuição do professor sobre as K=4 ações legais soma 1.0 (Bug B1 corrigido)
    teacher_dist = decision.teacher_policy_distribution()
    assert teacher_dist.shape == (4,)
    assert np.isclose(teacher_dist.sum(), 1.0)
    assert int(np.argmax(teacher_dist)) == 1  # scar_for_a_scar_red tem maior score (11.0)


def test_pointer_policy_variable_k_and_distinct_logits():
    """
    Verifica que a cabeça Pointer Action-In-Input da FaBCardTransformerNetwork
    produz probabilidades estritamente sobre as K ações legais e diferencia cartas distintas com mode=27.
    """
    torch.manual_seed(42)
    net = FaBCardTransformerNetwork(state_dim=832, hidden_dim=64, action_dim=32, num_layers=1, num_heads=2)
    net.eval()

    state = {
        "playerHero": "kassai_of_the_golden_sand",
        "opponentHero": "bravo_showstopper",
        "playerHealth": 35,
        "opponentHealth": 28,
        "opponentHandCount": 3,
        "playerHand": [
            {"cardNumber": "ravenous_rabble_red", "name": "ravenous_rabble_red", "power": 4, "cost": 0, "pitch": 1},
            {"cardNumber": "command_and_conquer_red", "name": "command_and_conquer_red", "power": 6, "cost": 2, "pitch": 1},
        ],
    }
    candidates = [
        {"type": "hand", "slot_idx": 0, "name": "ravenous_rabble_red", "mode": 27, "power": 4, "cost": 0, "pitch": 1, "has_go_again": True, "score": 5.0},
        {"type": "hand", "slot_idx": 1, "name": "command_and_conquer_red", "mode": 27, "power": 6, "cost": 2, "pitch": 1, "has_go_again": False, "score": 14.0},
    ]
    decision = build_decision(state, candidates=candidates, phase="M")
    probs_k, val = net.evaluate_decision(decision)

    assert probs_k.shape == (len(decision.legal_actions),)
    assert np.isclose(probs_k.sum(), 1.0, atol=1e-5)
    assert probs_k[0] != probs_k[1]  # Duas cartas distintas com mode=27 recebem probabilidades diferentes!
    assert -1.0 <= val <= 1.0


def test_single_tree_ismcts_availability_and_cache_key():
    """
    Verifica que:
      1. O PUCT com use_availability=True usa availability_count <= parent_visits;
      2. obs.cache_key() é idêntico entre dois mundos determinizados com mãos ocultas do oponente diferentes;
      3. search_single_tree_ismcts executa com 1 mundo por simulação e retorna decisão válida.
    """
    parent = MCTSNode(prior=1.0)
    parent.visit_count = 20

    child_rare = MCTSNode(prior=0.5, parent=parent, action_id=0)
    child_rare.visit_count = 2
    child_rare.value_sum = 1.0
    child_rare.availability_count = 3

    child_freq = MCTSNode(prior=0.5, parent=parent, action_id=1)
    child_freq.visit_count = 2
    child_freq.value_sum = 1.0
    child_freq.availability_count = 18

    score_rare = child_rare.puct_score(parent.visit_count, c_puct=1.4, use_availability=True)
    score_freq = child_freq.puct_score(parent.visit_count, c_puct=1.4, use_availability=True)
    assert score_rare != score_freq

    # Cache key idêntico entre mundos determinizados diferentes
    base_state = {
        "playerHero": "betsy",
        "opponentHero": "bravo",
        "playerHealth": 30,
        "opponentHealth": 30,
        "opponentHandCount": 2,
        "playerHand": [{"cardNumber": "pummel_red", "power": 4, "defense": 3, "pitch": 1}],
    }
    w1 = resample_from_infostate({**base_state, "opponentDiscard": [{"cardNumber": "sink_below_red", "pitch": 1}]}, rng=random.Random(1))
    w2 = resample_from_infostate({**base_state, "opponentDiscard": [{"cardNumber": "fate_foreseen_red", "pitch": 1}]}, rng=random.Random(2))

    obs1 = build_observation(base_state)
    obs_w1 = build_observation({**base_state, "opponentHand": w1.get("opponentHand")})
    assert obs1.cache_key() == obs_w1.cache_key()

    net = FaBCardTransformerNetwork(state_dim=832, hidden_dim=32, action_dim=32, num_layers=1, num_heads=2)
    engine = ISMCTSEngine(model=net, device="cpu")
    cands = [
        {"type": "hand", "slot_idx": 0, "name": "pummel_red", "mode": 27, "power": 4, "cost": 0, "pitch": 1, "score": 6.0},
        {"type": "pass_priority", "name": "pass_priority", "mode": 99, "score": 0.0},
    ]
    best_idx, pol_dist, log_info = engine.search_single_tree_ismcts(
        base_state,
        legal_actions=cands,
        num_simulations=6,
        max_depth=2,
    )
    assert best_idx in (0, 1)
    assert pol_dist.shape == (32,)
    assert log_info["total_votes"] > 0


def test_cc_infostate_resampling_and_pitch_stack():
    """
    Garante que resample_from_infostate respeita o limite de 3 cópias de CC
    e prioriza o opponentPitchHistory quando o deck entra no segundo ciclo.
    """
    state_second_cycle = {
        "opponentHero": "bravo_showstopper",
        "opponentHandCount": 2,
        "opponentDeckCount": 2,
        "opponentDiscard": [
            {"cardNumber": "command_and_conquer_red", "pitch": 1},
            {"cardNumber": "command_and_conquer_red", "pitch": 1},
            {"cardNumber": "command_and_conquer_red", "pitch": 1},
        ],
        "opponentPitchHistory": [
            {"cardNumber": "tear_asunder_blue", "pitch": 3, "power": 0, "defense": 3},
            {"cardNumber": "macho_grande_blue", "pitch": 3, "power": 6, "defense": 3},
        ],
    }
    world = resample_from_infostate(state_second_cycle, rng=random.Random(7))
    sampled_hand = world.get("opponentHand", ())
    assert len(sampled_hand) == 2
    sampled_slugs = {c.get("cardNumber") for c in sampled_hand}
    # Como as 3 cópias de C&C já estão no cemitério e o deck está no 2º ciclo (len <= pitch_history),
    # a mão sorteada deve vir do pitch stack e nunca conter uma 4ª cópia de command_and_conquer_red!
    assert "command_and_conquer_red" not in sampled_slugs
    assert sampled_slugs == {"tear_asunder_blue", "macho_grande_blue"}


def test_blunder_coaching_report_and_sprt_gating():
    """
    Verifica a geração do relatório contrafactual de erros de jogada para o time
    e os limites matemáticos do SPRT.
    """
    dummy_vec = np.zeros(832, dtype=np.float32)
    dummy_pol = np.zeros(32, dtype=np.float32)
    trajectory = [
        (dummy_vec, dummy_pol, 1, 2.0),
        (dummy_vec, dummy_pol, 1, -2.5),  # Queda de -4.5 -> Blunder severo
        (dummy_vec, dummy_pol, 1, -2.0),
    ]
    ismcts_logs = [
        {
            "turn": 4,
            "phase": "M",
            "chosen": "pass_priority",
            "level1_summary": {
                "pass_priority": {"action_id": 1, "votes": 3, "mean_q": -0.25, "mean_prior": 0.2},
                "command_and_conquer_red": {"action_id": 0, "votes": 15, "mean_q": 0.35, "mean_prior": 0.8},
            },
        }
    ]
    report = generate_tactical_coaching_report(trajectory, ismcts_logs=ismcts_logs, bot_player_id=1)
    assert len(report) >= 1
    assert report[0]["severity"] in ("BLUNDER", "INACCURACY")
    assert "best_alternative" in report[0]

    # SPRT boundaries
    res_accept = compute_sprt(wins=140, losses=80, p0=0.50, p1=0.55)
    assert res_accept["status"] == "accept"
    res_reject = compute_sprt(wins=60, losses=100, p0=0.50, p1=0.55)
    assert res_reject["status"] == "reject"
    res_cont = compute_sprt(wins=8, losses=7, p0=0.50, p1=0.55)
    assert res_cont["status"] == "continue"


def test_pointer_gradients_and_param_update_in_train_step():
    """
    Garante que GPUTrainingOrchestrator._train_step ativa model.forward_pointer(...)
    para batches com has_pointer_data=1, gerando gradientes não nulos e atualização em pointer_action_head.
    """
    torch.manual_seed(0)
    net = FaBCardTransformerNetwork(state_dim=832, hidden_dim=32, action_dim=32, num_layers=1, num_heads=2)
    optimizer = torch.optim.AdamW(net.parameters(), lr=1e-2)
    scaler = torch.amp.GradScaler("cuda", enabled=False) if hasattr(torch, "amp") and hasattr(torch.amp, "GradScaler") else torch.cuda.amp.GradScaler(enabled=False)

    state = {
        "playerHero": "jarl_vetreidi",
        "opponentHero": "ser_boltyn_breaker_of_dawn",
        "playerHealth": 36,
        "opponentHealth": 30,
        "opponentHandCount": 3,
        "playerHand": [
            {"cardNumber": "mangle_red", "name": "mangle_red", "power": 6, "cost": 4, "pitch": 1},
            {"cardNumber": "command_and_conquer_red", "name": "command_and_conquer_red", "power": 6, "cost": 2, "pitch": 1},
        ],
    }
    candidates = [
        {"type": "hand", "slot_idx": 0, "name": "mangle_red", "mode": 27, "power": 6, "cost": 4, "pitch": 1, "score": 6.0},
        {"type": "hand", "slot_idx": 1, "name": "command_and_conquer_red", "mode": 27, "power": 6, "cost": 2, "pitch": 1, "score": 12.0},
    ]
    decision = build_decision(state, candidates=candidates, phase="M")
    policy_k = np.array([0.10, 0.85, 0.05], dtype=np.float32)

    buf = ReplayBuffer(max_capacity=32, state_dim=832)
    for _ in range(4):
        buf.add_decision(decision, policy_k=policy_k, value=0.75, weight=1.0, aux_delta_hp=0.25, aux_turn_dmg=1.2, hero_id=1)

    before_params = [p.detach().clone() for p in net.pointer_action_head.parameters()]

    GPUTrainingOrchestrator.reset_instance()
    orch = GPUTrainingOrchestrator()
    try:
        metrics = orch._train_step(net, optimizer, scaler, buf, torch.device("cpu"), batch_size=4, use_amp=False)
        assert len(metrics) == 5
        assert all(np.isfinite(m) for m in metrics)

        grad_norm = sum(float(p.grad.abs().sum().item()) for p in net.pointer_action_head.parameters() if p.grad is not None)
        assert grad_norm > 0.0
        assert any(not torch.equal(b, p.detach()) for b, p in zip(before_params, net.pointer_action_head.parameters()))
    finally:
        GPUTrainingOrchestrator.reset_instance()


def test_replay_buffer_schema_v4_pointer_roundtrip(tmp_path):
    """
    Valida persistência schema_version=4 no ReplayBuffer.save()/load() para todos os 10 arrays Pointer
    e exposição completa em sample_batch(return_aux=True).
    """
    state = {
        "playerHero": "jarl_vetreidi",
        "opponentHero": "ser_boltyn_breaker_of_dawn",
        "playerHealth": 40,
        "opponentHealth": 34,
        "opponentHandCount": 4,
        "playerHand": [
            {"cardNumber": "ravenous_rabble_red", "name": "ravenous_rabble_red", "power": 4, "cost": 0, "pitch": 1},
            {"cardNumber": "scar_for_a_scar_red", "name": "scar_for_a_scar_red", "power": 4, "cost": 0, "pitch": 1},
        ],
    }
    candidates = [
        {"type": "hand", "slot_idx": 0, "name": "ravenous_rabble_red", "mode": 27, "power": 4, "cost": 0, "pitch": 1, "score": 7.0},
        {"type": "hand", "slot_idx": 1, "name": "scar_for_a_scar_red", "mode": 27, "power": 4, "cost": 0, "pitch": 1, "score": 9.5},
    ]
    decision = build_decision(state, candidates=candidates, phase="M")
    policy_k = np.array([0.25, 0.70, 0.05], dtype=np.float32)

    buf = ReplayBuffer(max_capacity=16, state_dim=832)
    buf.add_decision(decision, policy_k=policy_k, value=0.6, weight=1.5, aux_delta_hp=0.2, aux_turn_dmg=1.1, hero_id=3)
    buf.add(np.zeros(832, dtype=np.float32), np.full(32, 1.0 / 32.0, dtype=np.float32), value=-0.4, weight=0.8)

    ckpt_path = str(tmp_path / "replay_v4.npz")
    buf.save(ckpt_path)

    pointer_int_keys = (
        "has_pointer_data",
        "token_card_ids",
        "token_zones",
        "token_owners",
        "act_kinds",
        "act_token_idxs",
        "act_counts",
    )
    pointer_fp16_keys = ("token_scalars", "act_features", "teacher_policies")

    with np.load(ckpt_path) as data:
        assert int(data["schema_version"]) == 4
        for key in pointer_int_keys + pointer_fp16_keys:
            assert key in data.files

    buf2 = ReplayBuffer(max_capacity=16, state_dim=832)
    assert buf2.load(ckpt_path) is True
    assert len(buf2) == 2

    for key in pointer_int_keys:
        assert np.array_equal(getattr(buf2, key)[:2], getattr(buf, key)[:2])
    for key in pointer_fp16_keys:
        assert np.allclose(getattr(buf2, key)[:2].astype(np.float32), getattr(buf, key)[:2].astype(np.float32), atol=1e-3)

    _, _, _, aux_dict = buf2.sample_batch(batch_size=2, prioritized=False, return_aux=True)
    for key in ("has_pointer_data", "token_card_ids", "token_zones", "token_owners", "token_scalars", "act_kinds", "act_token_idxs", "act_features", "act_counts"):
        assert key in aux_dict
    assert "teacher_policies" in aux_dict or "teacher_policy" in aux_dict


def test_headless_to_buffer_to_train_step_e2e():
    """
    Integração ponta a ponta: HeadlessSelfPlayLoop -> ReplayBuffer.ingest_from_memory -> _train_step,
    validando .decision, .policy_k, ingestão Pointer e atualização da pointer_action_head.
    """
    torch.manual_seed(7)
    net = FaBCardTransformerNetwork(state_dim=832, hidden_dim=32, action_dim=32, num_layers=1, num_heads=2)
    env = HeadlessSelfPlayLoop(model=net, mcts_sims=1, device="cpu")

    traj, winner = env.play_game("jarl", "boltyn", seed=42)
    assert len(traj) > 0
    assert winner in (0, 1, 2)

    first_step = traj[0]
    state_vec, policy_vec, player_id = first_step
    assert state_vec.shape == (832,)
    assert policy_vec.shape == (32,)
    assert player_id in (1, 2)
    assert getattr(first_step, "decision", None) is not None
    assert getattr(first_step, "policy_k", None) is not None
    assert len(first_step.policy_k) == len(first_step.decision.legal_actions)

    buf = ReplayBuffer(max_capacity=512, state_dim=832)
    ingested = buf.ingest_from_memory([(traj, winner)])
    assert ingested == len(traj)
    assert len(buf) == len(traj)
    assert bool(buf.has_pointer_data[:len(buf)].any())

    optimizer = torch.optim.AdamW(net.parameters(), lr=1e-2)
    scaler = torch.amp.GradScaler("cuda", enabled=False) if hasattr(torch, "amp") and hasattr(torch.amp, "GradScaler") else torch.cuda.amp.GradScaler(enabled=False)
    before_params = [p.detach().clone() for p in net.pointer_action_head.parameters()]

    GPUTrainingOrchestrator.reset_instance()
    orch = GPUTrainingOrchestrator()
    try:
        metrics = orch._train_step(net, optimizer, scaler, buf, torch.device("cpu"), batch_size=min(16, len(buf)), use_amp=False)
        assert len(metrics) == 5
        assert all(np.isfinite(m) for m in metrics)
        assert any(not torch.equal(b, p.detach()) for b, p in zip(before_params, net.pointer_action_head.parameters()))
    finally:
        GPUTrainingOrchestrator.reset_instance()


@pytest.mark.parametrize("defender_leaf_val", [0.65, -0.80])
def test_single_tree_ismcts_depth2_and_2p_sign_inversion(defender_leaf_val):
    """
    Garante expansão de profundidade 2 (Ataque Fase M -> Defesa Fase B) e inversão de sinal 2P (-v)
    no backprop para o nó raiz em ISMCTSEngine.search_single_tree_ismcts.
    """
    class _MockPointerModel:
        def evaluate_decision(self, dec, device=None):
            k = len(dec.legal_actions)
            if dec.phase == "B":
                return np.full(k, 1.0 / max(1, k), dtype=np.float32), float(defender_leaf_val)
            priors = np.zeros(k, dtype=np.float32)
            priors[0] = 0.95
            if k > 1:
                priors[1:] = 0.05 / (k - 1)
            return priors, -0.95

    engine = ISMCTSEngine(model=_MockPointerModel(), device="cpu")
    orig_expand = engine._mcts._expand
    expand_trace = []

    def _spy_expand(node, actions, priors, state=None):
        orig_expand(node, actions, priors, state=state)
        expand_trace.append((node.action_id, node.parent is not None, [c.action_name for c in node.children.values()]))

    engine._mcts._expand = _spy_expand

    state = {
        "playerHero": "jarl_vetreidi",
        "opponentHero": "ser_boltyn_breaker_of_dawn",
        "playerHealth": 30,
        "opponentHealth": 30,
        "playerAP": 1,
        "turnPhase": "M",
        "opponentHandCount": 1,
        "opponentHand": [{"cardNumber": "sink_below_red", "defense": 4, "pitch": 1}],
        "opponentDiscard": [{"cardNumber": "sink_below_red", "defense": 4, "pitch": 1}],
        "playerHand": [{"cardNumber": "pummel_red", "name": "pummel_red", "power": 5, "defense": 3, "pitch": 1}],
    }
    legal_actions = [
        {"type": "hand", "slot_idx": 0, "name": "pummel_red", "mode": 27, "power": 5, "cost": 0, "pitch": 1, "score": 8.0},
        {"type": "pass_priority", "name": "pass_priority", "mode": 99, "score": 0.0},
    ]

    best_idx, policy_dist, log_info = engine.search_single_tree_ismcts(
        state,
        legal_actions=legal_actions,
        num_simulations=4,
        max_depth=2,
    )

    assert best_idx in (0, 1)
    assert np.isclose(policy_dist.sum(), 1.0, atol=1e-4)

    depth2_expansions = [entry for entry in expand_trace if entry[1] is True and entry[0] == 0]
    assert len(depth2_expansions) >= 1
    assert any("pass_block" in children_names for _, _, children_names in depth2_expansions)

    atk_summary = log_info["level1_summary"]["pummel_red"]
    assert atk_summary["votes"] >= 1
    assert atk_summary["mean_q"] == pytest.approx(-defender_leaf_val, abs=1e-4)


def test_hermetic_pytest_isolation_no_prod_leaks(tmp_path):
    """
    Garante que o harness pytest isola diretórios de logs, replay buffer e checkpoints
    em diretórios temporários em vez de vazar para logs/ ou data/ de produção.
    """
    prod_logs = (PROJECT_ROOT / "logs").resolve()
    prod_data = (PROJECT_ROOT / "data").resolve()
    tmp_root = Path(tempfile.gettempdir()).resolve()
    basetemp_root = tmp_path.resolve().parent

    guarded_paths = {
        "FAB_LOGS_DIR": os.environ.get("FAB_LOGS_DIR"),
        "FAB_ISMCTS_LOG_FILE": os.environ.get("FAB_ISMCTS_LOG_FILE"),
        "FAB_REPLAY_BUFFER_PATH": os.environ.get("FAB_REPLAY_BUFFER_PATH"),
        "SETTINGS.checkpoint_dir": SETTINGS.checkpoint_dir,
        "SETTINGS.teacher_checkpoint": SETTINGS.teacher_checkpoint,
        "SETTINGS.student_checkpoint": SETTINGS.student_checkpoint,
    }

    for label, raw_val in guarded_paths.items():
        assert raw_val, f"{label} deve estar configurado durante os testes"
        resolved = Path(raw_val).resolve()
        assert not resolved.is_relative_to(prod_logs), f"{label} apontando para logs/ de produção: {resolved}"
        assert not resolved.is_relative_to(prod_data), f"{label} apontando para data/ de produção: {resolved}"
        assert (
            resolved.is_relative_to(tmp_root)
            or resolved.is_relative_to(basetemp_root)
            or "pytest" in str(resolved).lower()
        ), f"{label} não está em diretório temporário do pytest: {resolved}"


def test_sim2real_trajectory_spooling_preserves_pointer_tensors(tmp_path):
    """Sim2RealStep -> save_trajectory_file -> ingest_trajectories preserva os tensores Pointer (e legado sem eles)."""
    from ai.experience_collector import Sim2RealStep, save_trajectory_file

    state = {
        "playerHero": "jarl_vetreidi",
        "playerHealth": 40,
        "opponentHealth": 34,
        "playerHand": [{"cardNumber": "ravenous_rabble_red", "name": "ravenous_rabble_red", "power": 4, "cost": 0, "pitch": 1}],
    }
    candidates = [{"type": "hand", "slot_idx": 0, "name": "ravenous_rabble_red", "mode": 27, "power": 4, "cost": 0, "pitch": 1, "score": 7.0}]
    decision = build_decision(state, candidates=candidates, phase="M")
    k = min(32, len(decision.legal_actions))
    pol = np.zeros(32, dtype=np.float32)
    pol[0] = 1.0
    vec = np.zeros(832, dtype=np.float32)
    traj = [
        Sim2RealStep((vec, pol, 1, None), decision=decision, policy_k=pol[:k].copy()),
        (vec, pol, 1, None),
    ]
    assert len(traj[0]) == 4
    out_dir = str(tmp_path / "trajs")
    assert save_trajectory_file(traj, winner_player_id=1, room_id="t", out_dir=out_dir)

    buf = ReplayBuffer(max_capacity=8, state_dim=832)
    assert buf.ingest_trajectories(out_dir) == 2
    assert buf.has_pointer_data[0] == 1 and buf.has_pointer_data[1] == 0
    assert int(buf.act_counts[0]) == k
    assert np.array_equal(buf.act_kinds[0][:k], decision.pack_action_tensors(max_k=32)[0][:k])


def test_shadow_mode_equipment_block_offset_64():
    """card_id=64 (offset GetPlayerCharacter) em Phase B resolve armadura e simula bloco sem consumir a mão."""
    from ai.shadow_mode import predict

    pre_state = {
        "turnPhase": "B",
        "playerHealth": 40,
        "opponentHealth": 40,
        "playerHand": [{"cardNumber": "ravenous_rabble_red", "name": "ravenous_rabble_red"}],
        "playerWeapons": [{"cardNumber": "dawnblade", "type": "W"}],
        "playerEquipment": [
            {"cardNumber": "helm_of_isens_peak", "slot": "head"},
            {"cardNumber": "breaking_scales", "slot": "chest"},
            {"cardNumber": "tectonic_plating", "slot": "legs"},
        ],
    }
    exp = predict(pre_state, "64", mode=3)
    assert exp is not None
    assert exp["card_consumed"] == "tectonic_plating"
    assert exp["zone"] == "equipment"
    assert exp["hand_count"] == 1
    assert predict(pre_state, "999", mode=3) is None
