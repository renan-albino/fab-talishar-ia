from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pytest
import torch

from ai.bot_runtime.client import _normalize_talishar_state
from ai.env.decision import build_decision
from ai.experience_collector import (
    ReplayBuffer,
    Sim2RealStep,
    SumTree,
    file_lock,
    save_trajectory_file,
)
from ai.mcts.batched_evaluator import ThreadBatchedEvaluator
from ai.model import FaBCardTransformerNetwork, STATE_DIM, create_model
from ai.training.headless_env import HeadlessSelfPlayLoop
from ai.game_simulator import ImmutableGameState
from deck_manager.repository import list_cc_legal_decks, save_deck_to_workspace
from deck_manager.validator import validate_deck_against_db


@pytest.mark.parametrize("capacity", [100, 1000])
def test_sumtree_update_batch_non_power_of_two(capacity):
    batch_tree = SumTree(capacity)
    ref_tree = SumTree(capacity)

    rng = np.random.default_rng(42 + capacity)
    indices = np.array([0, 1, capacity // 3, capacity // 2, capacity - 2, capacity - 1], dtype=np.int64)
    priorities = rng.uniform(0.1, 10.0, size=len(indices)).astype(np.float32)

    batch_tree.update_batch(indices, priorities)
    for idx, prio in zip(indices, priorities):
        ref_tree.update(int(idx), float(prio))

    assert np.isclose(batch_tree.tree[0], ref_tree.tree[0], rtol=1e-5, atol=1e-5)
    assert np.isclose(batch_tree.tree[0], float(np.sum(priorities)), rtol=1e-5, atol=1e-5)
    assert np.allclose(batch_tree.tree, ref_tree.tree, rtol=1e-5, atol=1e-5)


def test_file_lock_propagates_inner_exception_cleanly(tmp_path):
    target = str(tmp_path / "buffer.npz")
    with pytest.raises(ValueError, match="inner_boom"):
        with file_lock(target, timeout=1.0):
            raise ValueError("inner_boom")

    # Lock must be released cleanly so a subsequent acquisition succeeds
    acquired = False
    with file_lock(target, timeout=1.0):
        acquired = True
    assert acquired is True


def test_create_model_infers_hidden_dim_64_from_checkpoint(tmp_path):
    ckpt = tmp_path / "model_h64.pt"
    model_64 = FaBCardTransformerNetwork(hidden_dim=64, num_layers=2)
    torch.save({"model_state_dict": model_64.state_dict()}, str(ckpt))

    loaded, dev = create_model(checkpoint_path=str(ckpt), device="cpu")
    assert dev.type == "cpu"
    assert loaded.hidden_dim == 64
    assert loaded.num_layers == 2


def test_save_trajectory_and_ingest_preserves_policy_k_and_hero_id(tmp_path):
    state = {
        "playerHealth": 40,
        "opponentHealth": 40,
        "turnPhase": "M",
        "playerAP": 1,
        "playerHand": [{"cardNumber": "snatch_red", "cost": 0, "power": 4, "pitch": 1}],
    }
    candidates = [
        {"type": "hand", "cardNumber": "snatch_red", "slot_idx": 0, "mode": 27},
        {"type": "pass_priority", "mode": 31},
    ]
    dec = build_decision(state, candidates=candidates, include_pass=False, player_id=1)
    policy_k = np.array([0.8, 0.2], dtype=np.float32)

    state_vec = np.zeros(STATE_DIM, dtype=np.float32)
    dummy_flat = np.zeros(32, dtype=np.float32)
    step = Sim2RealStep((state_vec, dummy_flat, 1, 0.0), decision=dec, policy_k=policy_k)

    traj_dir = str(tmp_path / "trajectories")
    saved = save_trajectory_file(
        [step],
        winner_player_id=1,
        room_id="r1",
        player_id=1,
        out_dir=traj_dir,
        hero_id=17,
    )
    assert saved

    buf = ReplayBuffer(max_capacity=16)
    ingested = buf.ingest_trajectories(traj_dir)
    assert ingested == 1
    assert int(buf.hero_ids[0]) == 17
    assert int(buf.has_pointer_data[0]) == 1
    assert np.allclose(buf.policies[0, :2], policy_k, atol=1e-5)


def test_normalize_talishar_state_pitch_opp_hand_and_hero_in_equipment():
    raw = {
        "turnPhase": {"turnPhase": "M", "caption": "Action Phase"},
        "playerPitchCount": 3,
        "opponentHand": [{"cardNumber": "card_a"}, {"cardNumber": "card_b"}],
        "opponentHandCount": 0,
        "playerEquipment": [{"cardNumber": "ser_boltyn_breaker_of_dawn", "type": "C"}],
    }
    norm = _normalize_talishar_state(raw)
    assert norm["turnPhase"] == "M"
    assert norm["playerResources"] == [3, 0]
    assert norm["opponentHandCount"] == 2
    assert norm["playerHero"]["cardNumber"] == "ser_boltyn_breaker_of_dawn"


def test_list_cc_legal_decks_filters_living_legends_with_display_name(tmp_path):
    ll_deck = {
        "name": "Dromai LL Test",
        "format": "cc",
        "hero_name": "Dromai, Ash Artist",
        "cards": [
            {"identifier": "dromai_ash_artist", "total": 1},
            {"identifier": "sink_below_red", "total": 3},
        ] + [{"identifier": f"generic_{i}", "total": 3} for i in range(20)],
    }
    legal_deck = {
        "name": "Boltyn Legal Test",
        "format": "cc",
        "hero_name": "Ser Boltyn, Breaker of Dawn",
        "cards": [
            {"identifier": "ser_boltyn_breaker_of_dawn", "total": 1},
            {"identifier": "sink_below_red", "total": 3},
        ] + [{"identifier": f"generic_{i}", "total": 3} for i in range(20)],
    }
    save_deck_to_workspace(ll_deck, base_dir=str(tmp_path))
    save_deck_to_workspace(legal_deck, base_dir=str(tmp_path))

    legal_list = list_cc_legal_decks(base_dir=str(tmp_path))
    slugs = [d["slug"] for d in legal_list]
    assert "boltyn_legal_test" in slugs
    assert "dromai_ll_test" not in slugs


def test_validator_cc_living_legend_banned_max_cards_and_legendary_equipment():
    # Living Legend hero + CC banned card + >80 non-hero cards + 2 copies of Legendary equipment
    deck = {
        "format": "cc",
        "cards": [
            {"identifier": "dromai_ash_artist", "total": 1},
            {"identifier": "art_of_war_yellow", "total": 1},
            {"identifier": "fyendals_spring_tunic", "total": 2},
        ] + [{"identifier": "sink_below_red", "total": 81}],
    }
    is_valid, errors, _ = validate_deck_against_db(deck)
    assert not is_valid
    assert any("Living Legend" in e for e in errors)
    assert any("banida" in e for e in errors)
    assert any("Equipamento Lendário" in e for e in errors)
    assert any("excede o máximo permitido" in e for e in errors)


def test_thread_batched_evaluator_pointer_batching():
    model = FaBCardTransformerNetwork(hidden_dim=64, num_layers=1)
    model.eval()
    state = {
        "playerHealth": 40,
        "opponentHealth": 40,
        "turnPhase": "M",
        "playerAP": 1,
        "playerHand": [
            {"cardNumber": "snatch_red", "cost": 0, "power": 4, "pitch": 1},
            {"cardNumber": "sink_below_red", "cost": 0, "defense": 4, "pitch": 1},
        ],
    }
    candidates = [
        {"type": "hand", "cardNumber": "snatch_red", "slot_idx": 0, "mode": 27},
        {"type": "hand", "cardNumber": "sink_below_red", "slot_idx": 1, "mode": 27},
        {"type": "pass_priority", "mode": 31},
    ]
    dec = build_decision(state, candidates=candidates, include_pass=False, player_id=1)

    with ThreadBatchedEvaluator(model, device="cpu", max_batch_size=8, batch_timeout_ms=2.0) as ev:
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: ev.evaluate_decision(dec), range(6)))

    for probs_k, val in results:
        assert probs_k.shape == (len(dec.legal_actions),)
        assert np.isclose(float(probs_k.sum()), 1.0, atol=1e-4)
        assert -1.0 <= float(val) <= 1.0


def test_headless_self_play_equipment_durability_and_weapon_once_per_turn():
    model = FaBCardTransformerNetwork(hidden_dim=64, num_layers=1)
    loop = HeadlessSelfPlayLoop(model=model, mcts_sims=2, device="cpu")

    # 1. Broken equipment (isBroken=True) must not be offered as a block candidate
    def_state = ImmutableGameState({
        "turnPhase": "B",
        "phase": "B",
        "playerEquipment": (
            ImmutableGameState({"cardNumber": "broken_helm", "name": "Broken Helm", "defense": 2, "isBroken": True}),
            ImmutableGameState({"cardNumber": "intact_helm", "name": "Intact Helm", "defense": 2, "isBroken": False}),
        ),
        "playerHand": tuple(),
        "activeChainLink": ImmutableGameState({"power": 4}),
    })
    def_actions = loop._get_legal_actions(def_state)
    eq_names = [a.get("name") for a in def_actions if a.get("is_equipment")]
    assert "Intact Helm" in eq_names
    assert "Broken Helm" not in eq_names

    # 2. Weapon marked as used this turn must not be offered again in the same turn
    atk_state = ImmutableGameState({
        "turnPhase": "M",
        "phase": "M",
        "playerAP": 1,
        "playerResources": (3, 0),
        "playerHand": tuple(),
        "playerWeapons": (
            ImmutableGameState({"cardNumber": "dawnblade", "name": "Dawnblade", "cost": 1, "power": 3, "used": True}),
            ImmutableGameState({"cardNumber": "hatchet", "name": "Hatchet", "cost": 1, "power": 2, "used": False}),
        ),
        "weaponsUsedThisTurn": (0,),
    })
    atk_actions = loop._get_legal_actions(atk_state)
    wep_names = [a.get("name") for a in atk_actions if a.get("type") == "weapon"]
    assert "Hatchet" in wep_names
    assert "Dawnblade" not in wep_names
