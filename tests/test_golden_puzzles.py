import copy
import json
import os
import pytest

from ai.policy_engine import PolicyEngine

PUZZLES_DIR = "tests/puzzles"


def load_puzzles():
    puzzles = []
    if not os.path.exists(PUZZLES_DIR):
        return puzzles
    for root, _, files in os.walk(PUZZLES_DIR):
        for file in sorted(files):
            if file.endswith(".json"):
                path = os.path.join(root, file)
                with open(path, "r", encoding="utf-8") as f:
                    puzzles.append((path, json.load(f)))
    return puzzles


def _normalize_puzzle_state(raw_state: dict) -> dict:
    state = copy.deepcopy(raw_state)
    hand = []
    for card in state.get("playerHand", []):
        if isinstance(card, dict) and "id" in card and "cardNumber" not in card:
            c = dict(card)
            c.setdefault("cardNumber", c["id"])
            c.setdefault("actionDataOverride", c["id"])
            c.setdefault("action", 27)
            hand.append(c)
        else:
            hand.append(card)
    state["playerHand"] = hand
    return state


def _extract_phase(state: dict) -> str:
    tp = state.get("turnPhase", "M")
    if isinstance(tp, dict):
        tp = tp.get("turnPhase", "M")
    return str(tp or "M").upper()


@pytest.mark.parametrize("path, puzzle", load_puzzles())
def test_golden_puzzle_structure(path, puzzle):
    assert "setup" in puzzle
    assert "state" in puzzle
    assert "expected_best_action" in puzzle


@pytest.mark.parametrize("path, puzzle", load_puzzles())
def test_golden_puzzle_policy_decision(path, puzzle):
    hero = str(puzzle.get("setup", {}).get("hero", "generic"))
    state = _normalize_puzzle_state(puzzle["state"])
    expected = puzzle["expected_best_action"]
    phase = _extract_phase(state)

    engine = PolicyEngine(
        hero_name=hero,
        model_path="__nonexistent__",
        use_gpu=False,
        num_mcts_sims=0,
    )

    exp_type = str(expected.get("type", "")).lower()
    exp_card = str(expected.get("card_id") or expected.get("card") or "").lower()

    if phase in ("M", "MAIN"):
        chosen = engine.select_best_attack(state)
        if exp_type in ("pass", "pass_priority"):
            assert chosen is None, f"{path}: expected pass, got {chosen}"
        else:
            assert chosen is not None, f"{path}: expected {expected}, got None"
            if exp_card:
                chosen_ids = {
                    str(chosen.get("card_id", "")).lower(),
                    str(chosen.get("name", "")).lower(),
                    str(chosen.get("cardNumber", "")).lower(),
                }
                assert exp_card in chosen_ids, f"{path}: expected {exp_card}, got {chosen}"
    elif phase in ("B", "DEFENSE"):
        blocks = engine.select_defense_blocks(state)
        if exp_type in ("pass", "no_block"):
            assert blocks == [], f"{path}: expected no block, got {blocks}"
        elif exp_card:
            block_names = {str(b[2]).lower() for b in blocks}
            assert exp_card in block_names, f"{path}: expected {exp_card} in {blocks}"
    elif phase in ("P", "PITCH"):
        pitched = engine.select_best_pitch_card(state)
        assert pitched is not None, f"{path}: expected pitch card, got None"
        if exp_card:
            assert exp_card == str(pitched[1]).lower()
    elif phase in ("ARS", "ARSENAL"):
        ars = engine.select_arsenal_card(state)
        if exp_type in ("pass", "pass_priority"):
            assert ars is None
        elif exp_card:
            assert ars is not None and exp_card in {str(ars[0]).lower(), str(ars[1]).lower()}
