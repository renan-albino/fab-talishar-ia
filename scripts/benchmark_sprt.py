"""
scripts/benchmark_sprt.py
=========================
Sequential Probability Ratio Test (SPRT - Wald, 1945) e benchmark pareado espelhado
para avaliação estatística e gating de modelos Challenger vs Baseline em Flesh and Blood.
"""

import os
import sys
import math
import random
from typing import Dict, Any, List, Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from deck_manager.repository import list_cc_legal_decks


def compute_sprt(
    wins: int,
    losses: int,
    draws: int = 0,
    p0: float = 0.50,
    p1: float = 0.55,
    alpha: float = 0.05,
    beta: float = 0.05,
) -> Dict[str, Any]:
    """
    Calcula o Sequential Probability Ratio Test (Wald, 1945) para hipótese H1 (winrate = p1)
    contra H0 (winrate = p0), com taxas de erro Tipo I (alpha) e Tipo II (beta).
    """
    lo = math.log(beta / (1.0 - alpha))
    hi = math.log((1.0 - beta) / alpha)

    eff_wins = float(wins) + 0.5 * float(draws)
    eff_losses = float(losses) + 0.5 * float(draws)

    llr = eff_wins * math.log(p1 / p0) + eff_losses * math.log((1.0 - p1) / (1.0 - p0))
    status = "accept" if llr >= hi else ("reject" if llr <= lo else "continue")

    return {
        "status": status,
        "llr": round(llr, 4),
        "lower_bound": round(lo, 4),
        "upper_bound": round(hi, 4),
        "wins": int(wins),
        "losses": int(losses),
        "draws": int(draws),
        "winrate": round(eff_wins / max(1.0, eff_wins + eff_losses), 4),
    }


def run_paired_sprt_benchmark(
    challenger_model,
    baseline_model,
    decks_pool: Optional[List[str]] = None,
    max_pairs: int = 24,
    mcts_sims: int = 8,
    device: str = "cpu",
    p0: float = 0.50,
    p1: float = 0.55,
    alpha: float = 0.05,
    beta: float = 0.05,
) -> Dict[str, Any]:
    """
    Executa pares de partidas espelhadas (mesma seed e mesmo par de decks invertendo P1/P2)
    entre challenger_model e baseline_model com parada antecipada via SPRT.
    """
    pool = list(decks_pool) if decks_pool else [
        d["slug"] for d in list_cc_legal_decks() if isinstance(d, dict) and d.get("slug")
    ]
    if not pool:
        pool = ["default_deck_1", "default_deck_2"]

    from ai.training.headless_env import HeadlessSelfPlayLoop

    loop_challenger_p1 = HeadlessSelfPlayLoop(
        challenger_model, opp_model=baseline_model, mcts_sims=mcts_sims, device=device
    )
    loop_baseline_p1 = HeadlessSelfPlayLoop(
        baseline_model, opp_model=challenger_model, mcts_sims=mcts_sims, device=device
    )

    def _play(loop, d1, d2, opp, seed):
        try:
            return loop.play_game(d1, d2, opp_model=opp, seed=seed)
        except TypeError:
            return loop.play_game(d1, d2, opp_model=opp)

    wins = 0
    losses = 0
    draws = 0
    sprt = compute_sprt(0, 0, 0, p0=p0, p1=p1, alpha=alpha, beta=beta)
    sprt["pairs_played"] = 0
    sprt["games_played"] = 0
    sprt["promoted"] = False

    for i in range(max_pairs):
        d1 = pool[i % len(pool)]
        d2 = pool[(i + 1) % len(pool)]
        pair_seed = 1000 + i

        # Jogo 1: challenger (P1, d1) vs baseline (P2, d2)
        random.seed(pair_seed)
        _, w1 = _play(loop_challenger_p1, d1, d2, baseline_model, pair_seed)
        if w1 == 1:
            wins += 1
        elif w1 == 2:
            losses += 1
        else:
            draws += 1

        # Jogo 2 (espelhado): baseline (P1, d1) vs challenger (P2, d2)
        random.seed(pair_seed)
        _, w2 = _play(loop_baseline_p1, d1, d2, challenger_model, pair_seed)
        if w2 == 2:
            wins += 1
        elif w2 == 1:
            losses += 1
        else:
            draws += 1

        sprt = compute_sprt(wins, losses, draws, p0=p0, p1=p1, alpha=alpha, beta=beta)
        sprt["pairs_played"] = i + 1
        sprt["games_played"] = wins + losses + draws
        if sprt["status"] in ("accept", "reject"):
            break

    sprt["promoted"] = bool(
        sprt.get("status") == "accept"
        or (sprt.get("games_played", 0) >= 40 and sprt.get("winrate", 0.0) >= 0.55)
    )
    return sprt
