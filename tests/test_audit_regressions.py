"""
Regression tests for the verified bugs from Implementation Plan V2.
Each test reproduces a confirmed bug and must fail before the fix and pass after.
"""
import os
import time
import inspect
import numpy as np
import pytest


def test_c1_save_trajectory_file_accepts_string_hero_id(tmp_path):
    """Bug #1: save_trajectory_file must not crash on string hero_id (e.g. 'jarl_vetreidi' or '')."""
    from ai.experience_collector import save_trajectory_file, Sim2RealStep

    step = Sim2RealStep((np.zeros(832, dtype=np.float32), np.ones(32, dtype=np.float32) / 32, 1, 0.5))
    out_dir = str(tmp_path / "trajectories")

    p1 = save_trajectory_file([step], winner_player_id=1, room_id="r1", player_id=1, out_dir=out_dir, hero_id="jarl_vetreidi")
    p2 = save_trajectory_file([step], winner_player_id=1, room_id="r2", player_id=1, out_dir=out_dir, hero_id="")
    p3 = save_trajectory_file([step], winner_player_id=1, room_id="r3", player_id=1, out_dir=out_dir, hero_id=7)

    assert os.path.exists(p1)
    assert os.path.exists(p2)
    assert os.path.exists(p3)

    with np.load(p1) as d1, np.load(p2) as d2, np.load(p3) as d3:
        assert d1["hero_ids"].dtype == np.int32
        assert int(d1["hero_ids"][0]) > 0
        assert int(d2["hero_ids"][0]) == 0
        assert int(d3["hero_ids"][0]) == 7


def test_c2_assimilation_has_no_nested_file_lock_and_saves_buffer(tmp_path):
    """Bug #2: assimilation.py must not wrap atomic_torch_save in outer file_lock, and must persist buffer safely."""
    from ai.training import assimilation
    from ai.experience_collector import ReplayBuffer, save_trajectory_file, Sim2RealStep

    src = inspect.getsource(assimilation._run_assimilation_job)
    assert "with file_lock(" not in src, "Outer file_lock around atomic_torch_save causes self-deadlock"
    assert "buffer.save(" in src, "assimilation._run_assimilation_job must persist buffer.save() after ingesting trajectories"

    # Crash-safety: save_before_delete=True must preserve .npz on disk if buffer.save() raises
    traj_dir = str(tmp_path / "traj_crash")
    step = Sim2RealStep((np.zeros(832, dtype=np.float32), np.ones(32, dtype=np.float32) / 32, 1, 0.5))
    fpath = save_trajectory_file([step], winner_player_id=1, room_id="r_crash", player_id=1, out_dir=traj_dir, hero_id="jarl")
    buf = ReplayBuffer(max_capacity=64)

    def _boom():
        raise RuntimeError("disk full")

    buf.save = _boom
    with pytest.raises(RuntimeError, match="disk full"):
        buf.ingest_trajectories(traj_dir, save_before_delete=True)
    assert os.path.exists(fpath), "Trajectory .npz must remain on disk if buffer.save() fails"


def test_c3_headless_upkeep_draws_only_turn_player_after_turn_zero():
    """Bug #3 (CR 4.4.3f): Only turn-player draws to intellect after Turn 0; both draw on Turn 0."""
    from ai.training.headless_env import HeadlessSelfPlayLoop
    from ai.mcts.state import ImmutableGameState

    loop = object.__new__(HeadlessSelfPlayLoop)
    base_state = ImmutableGameState({
        "playerHand": ("a",),
        "playerDeck": tuple(f"d{i}" for i in range(10)),
        "playerPitch": (),
        "opponentHand": ("b",),
        "opponentDeck": tuple(f"e{i}" for i in range(10)),
        "opponentPitch": (),
        "playerHealth": 40,
        "opponentHealth": 40,
        "turnNo": 5,
    })

    # Normal turn (not Turn 0): only the player ending their turn (now opponentHand after swap) draws to 4
    after_normal = loop._upkeep_and_swap(base_state)
    assert len(after_normal["opponentHand"]) == 4
    assert len(after_normal["playerHand"]) == 1, "Non-turn player must NOT draw to intellect after Turn 0"

    # Turn 0 (first turn of game): both players draw to intellect
    sig = inspect.signature(loop._upkeep_and_swap)
    assert "first_turn" in sig.parameters
    after_t0 = loop._upkeep_and_swap(base_state, first_turn=True)
    assert len(after_t0["opponentHand"]) == 4
    assert len(after_t0["playerHand"]) == 4


def test_c4_teacher_policy_distribution_zeros_when_all_scores_equal():
    """Bug #4: Unscored/uniform candidates must produce all-zeros teacher dist so KL turns off (no uniform pull)."""
    from ai.env.decision import build_decision

    cands = [{"type": "attack", "mode": 27, "slot_idx": i, "power": 3 + i} for i in range(4)]
    dec = build_decision({"playerHand": [], "turnPhase": "M"}, cands, phase="M")
    dist = dec.teacher_policy_distribution()
    assert np.allclose(dist, 0.0), f"Expected all-zeros teacher dist for equal scores, got {dist}"

    # When scores actually differ, distribution must still be valid softmax summing to 1.0
    scored = [
        {"type": "attack", "mode": 27, "slot_idx": 0, "power": 4, "score": 10.0},
        {"type": "attack", "mode": 27, "slot_idx": 1, "power": 3, "score": 2.0},
    ]
    dec_s = build_decision({"playerHand": [], "turnPhase": "M"}, scored, phase="M", include_pass=False)
    dist_s = dec_s.teacher_policy_distribution()
    assert pytest.approx(float(dist_s.sum()), abs=1e-5) == 1.0
    assert dist_s[0] > dist_s[1]


def test_c5_teacher_score_does_not_leak_into_action_features():
    """Bug #5: Pointer action input features must be invariant to heuristic teacher_score."""
    from ai.env.decision import build_decision, ACTION_FEAT_DIM

    base = {"type": "attack", "mode": 27, "slot_idx": 0, "power": 4, "cost": 1, "pitch": 1}
    d0 = build_decision({"turnPhase": "M"}, [dict(base, score=0.0)], phase="M", include_pass=False)
    d30 = build_decision({"turnPhase": "M"}, [dict(base, score=30.0)], phase="M", include_pass=False)

    f0 = d0.legal_actions[0].features
    f30 = d30.legal_actions[0].features
    assert f0.shape == (ACTION_FEAT_DIM,)
    assert np.allclose(f0, f30), f"teacher_score leaked into action features: {f0} vs {f30}"
    assert float(f30[7]) == 0.0


def test_h1_dynamic_rule_tuner_counts_jogador_and_bot_ai_wins(tmp_path, monkeypatch):
    """Bug #6: dynamic_rule_tuner must match 'Jogador 1 (...)', 'Jogador 2 (...)', and 'Bot AI (...)' winners."""
    import stats.db as stats_db
    import ai.dynamic_rule_tuner as drt

    isolated_db = str(tmp_path / "audit_tuner_test.db")
    monkeypatch.setattr(stats_db, "DB_FILE", isolated_db)
    monkeypatch.setenv("FAB_STATS_DB_PATH", isolated_db)

    deck_a = "__audit_tuner_deck_a__"
    deck_b = "__audit_tuner_deck_b__"
    with stats_db.get_connection() as conn:
        rows = [
            ("audit_tuner_1", "2026-12-19", f"Jogador 1 ({deck_a})", deck_a, deck_b, 12, 0, 8),
            ("audit_tuner_2", "2026-12-19", f"Jogador 1 ({deck_a})", deck_a, deck_b, 9, 0, 9),
            ("audit_tuner_3", "2026-12-19", f"Jogador 2 ({deck_b})", deck_a, deck_b, 0, 6, 10),
            ("audit_tuner_4", "2026-12-19", f"Bot AI ({deck_a})", deck_b, deck_a, 0, 14, 7),
            ("audit_tuner_5", "2026-12-19", f"Bot AI ({deck_b})", deck_a, deck_b, 0, 11, 7),
        ]
        conn.executemany(
            "INSERT INTO match_history(room_id,date,winner,p1_deck,p2_deck,p1_health,p2_health,turns) VALUES (?,?,?,?,?,?,?,?)",
            rows,
        )
        conn.commit()

    metrics = drt._fetch_deck_match_metrics(deck_a)
    assert metrics["matches"] == 5
    assert pytest.approx(metrics["win_rate"], abs=1e-4) == 0.6


def test_h2_ismcts_depth2_def_state_uses_tuple_player_resources():
    """Bug #7: def_state in search_single_tree_ismcts must pass a 2-tuple for playerResources so vec[2] != 0."""
    from ai.mcts.ismcts import ISMCTSEngine
    from ai.model import FaBCardTransformerNetwork

    src = inspect.getsource(ISMCTSEngine.search_single_tree_ismcts)
    assert '"playerResources": (' in src, "def_state must construct playerResources as a 2-tuple (floating, 0)"

    vec_tuple = FaBCardTransformerNetwork.extract_state_vector({"playerResources": (3, 0)})
    assert vec_tuple[2] > 0.0


def test_h3_is_bot_running_for_game_exact_room_token(monkeypatch):
    """Bug #8: is_bot_running_for_game must match exact --room <id> token, not substring."""
    import frontend_manager as fm
    import psutil

    class FakeProc:
        def __init__(self, cmdline):
            self.info = {"status": "running", "cmdline": cmdline}

    procs = [
        FakeProc(["python", "bot_client.py", "--room", "Train_110", "--mcts-sims", "10"]),
        FakeProc(["python", "bot_client.py", "--room=42", "--mcts-sims", "10"]),
    ]
    monkeypatch.setattr(psutil, "process_iter", lambda *a, **k: procs)

    assert fm.is_bot_running_for_game("1") is False
    assert fm.is_bot_running_for_game("10") is False
    assert fm.is_bot_running_for_game("Train_110") is True
    assert fm.is_bot_running_for_game("42") is True


def test_h4_headless_run_search_masks_opponent_hand_when_not_ismcts():
    """Bug #9: Non-ISMCTS _run_search must mask opponentHand so MCTS rollouts are not clairvoyant."""
    from ai.training.headless_env import HeadlessSelfPlayLoop
    from ai.mcts.state import ImmutableGameState

    captured = {}

    class DummyEngine:
        last_policy_k = np.array([1.0], dtype=np.float32)

        def search(self, state, legal_actions, **kwargs):
            captured["opponentHand"] = state.get("opponentHand")
            captured["opponentHandCount"] = state.get("opponentHandCount")
            return 0, np.ones(32, dtype=np.float32) / 32.0

    loop = object.__new__(HeadlessSelfPlayLoop)
    st = ImmutableGameState({
        "playerHand": ("a",),
        "opponentHand": ("secret_1", "secret_2", "secret_3"),
        "opponentHandCount": 3,
    })
    loop._run_search(
        engine=DummyEngine(),
        state=st,
        legal_actions=[{"type": "pass_priority", "mode": 31}],
        num_sims=2,
        state_vec=np.zeros(832, dtype=np.float32),
        training_mode=True,
        use_ismcts=False,
    )
    assert captured["opponentHand"] == ()
    assert captured["opponentHandCount"] == 3


def test_m1_orchestrator_train_step_passes_epoch_ratio_for_per_beta():
    """Bug #10: GPUTrainingOrchestrator._train_step must pass epoch_ratio to buffer.sample_batch."""
    from ai.training.orchestrator import GPUTrainingOrchestrator

    src = inspect.getsource(GPUTrainingOrchestrator._train_step)
    assert "epoch_ratio=" in src, "_train_step must pass epoch_ratio to buffer.sample_batch for PER beta annealing"


def test_c6_simulate_attack_removes_hand_card_at_index_zero_and_mixed_case():
    """Regression: simulate_attack must remove index-0 hand cards via card_index/slot_idx AND case-insensitive fallback."""
    from ai.game_simulator import GameSimulator
    from ai.mcts.state import ImmutableGameState

    card0 = {"name": "Everbloom // Life", "cardNumber": "everbloom_life_blue", "cost": 0, "power": 0, "pitch": 3, "has_go_again": True}
    card1 = {"name": "Command and Conquer", "cardNumber": "command_and_conquer_red", "cost": 2, "power": 6, "pitch": 1}
    st = ImmutableGameState({"playerHand": (card0, card1), "playerAP": 1, "playerResources": (0, 0), "playerHealth": 40, "opponentHealth": 40})

    # 1. Index 0 via card_index / slot_idx (no card_idx key, falsy 0!)
    act_idx0 = {"type": "hand", "name": "Everbloom // Life", "cardNumber": "everbloom_life_blue", "card_index": 0, "slot_idx": 0, "cost": 0, "power": 0, "has_go_again": True}
    nxt1, _ = GameSimulator.simulate_step(st, act_idx0, with_vector=False, resolve_combat_heuristically=False)
    assert len(nxt1["playerHand"]) == 1, "Index-0 card was not removed from playerHand"
    assert nxt1["playerHand"][0]["cardNumber"] == "command_and_conquer_red"

    # 2. Fallback name match with mixed case and no index key
    act_name_only = {"type": "hand", "name": "Everbloom // Life", "cardNumber": "everbloom_life_blue", "cost": 0, "power": 0, "has_go_again": True}
    nxt2, _ = GameSimulator.simulate_step(st, act_name_only, with_vector=False, resolve_combat_heuristically=False)
    assert len(nxt2["playerHand"]) == 1, "Case-insensitive fallback failed to remove mixed-case card from playerHand"

    # 3. Arsenal & banish removal (index 0 and mixed-case fallback)
    st_zones = ImmutableGameState({"playerArsenal": (card0,), "playerBanish": (card0,), "playerAP": 1, "playerResources": (0, 0), "playerHealth": 40, "opponentHealth": 40})
    nxt_ars, _ = GameSimulator.simulate_step(st_zones, {"type": "arsenal", "card_index": 0, "cost": 0, "power": 0}, with_vector=False, resolve_combat_heuristically=False)
    assert len(nxt_ars["playerArsenal"]) == 0
    nxt_ban, _ = GameSimulator.simulate_step(st_zones, {"type": "banish", "name": "Everbloom // Life", "cost": 0, "power": 0}, with_vector=False, resolve_combat_heuristically=False)
    assert len(nxt_ban["playerBanish"]) == 0

    # 4. HeadlessSelfPlayLoop._get_legal_actions emits card_idx for hand cards
    from ai.training.headless_env import HeadlessSelfPlayLoop
    loop = object.__new__(HeadlessSelfPlayLoop)
    loop.cards_db = {}
    acts = loop._get_legal_actions(st)
    hand_acts = [a for a in acts if a.get("type") == "hand"]
    assert hand_acts and all("card_idx" in a for a in hand_acts)


def test_c7_simulate_pitch_removes_hand_card_at_index_zero():
    """Regression: simulate_pitch must resolve card_index/slot_idx=0 safely (never skipping falsy 0)."""
    from ai.game_simulator import GameSimulator
    from ai.mcts.state import ImmutableGameState

    c0 = {"name": "Everbloom // Life", "cardNumber": "everbloom_life_blue", "pitch": 3}
    c1 = {"name": "Sink Below", "cardNumber": "sink_below_red", "pitch": 1}
    st = ImmutableGameState({"playerHand": (c0, c1), "playerResources": (0, 2)})

    nxt = GameSimulator.simulate_pitch(st, {"type": "pitch", "card_index": 0, "slot_idx": 0, "pitch": 3})
    assert len(nxt["playerHand"]) == 1
    assert len(nxt["playerPitch"]) == 1
    assert nxt["playerResources"][0] == 1

