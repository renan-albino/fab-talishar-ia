"""
ai/training/matchup_engine.py
=============================
Gerenciador de pareamento balanceado para treinamento autônomo.
Gera ciclos completos de confrontos (todos contra todos, em ambas as orientações host/joiner)
embaralhados aleatoriamente, garantindo que nenhum matchup fique repetindo em loop
e que todos os heróis/decks do pool tenham representação estatística uniforme.
"""

import random
import collections
import threading
from collections import defaultdict
from typing import Dict, Any, List, Optional, Tuple


class RoundRobinMatchupEngine:
    """
    Gerenciador de pareamento balanceado para treinamento autônomo.
    Gera ciclos completos de confrontos (todos contra todos, em ambas as orientações host/joiner)
    embaralhados aleatoriamente, garantindo que nenhum matchup fique repetindo em loop
    e que todos os heróis/decks do pool tenham representação estatística uniforme.
    """

    def __init__(self, seed: Optional[int] = None):
        self.rng = random.Random(seed)
        self._current_pool: List[str] = []
        self._cycle_queue = collections.deque()
        self.pair_counts: Dict[Tuple[str, str], int] = defaultdict(int)
        self._lock = threading.Lock()

    def _get_fallback_deck(self) -> str:
        try:
            from deck_manager.repository import list_saved_decks
            saved = list_saved_decks()
            return saved[0]["slug"] if saved else "betsy"
        except Exception:
            return "betsy"

    def _generate_cycle(
        self,
        pool: List[str],
        mode: str = "cross",
        deck_weights: Optional[Dict[str, float]] = None,
    ) -> collections.deque:
        if not pool:
            fallback = self._get_fallback_deck()
            return collections.deque([(fallback, fallback)])

        w_map = (
            {d: max(0.25, float(deck_weights.get(d, 1.0))) for d in pool}
            if deck_weights
            else None
        )
        min_w = min(w_map.values()) if w_map else 1.0

        if len(pool) == 1 or mode == "mirror":
            pairs: List[Tuple[str, str]] = []
            for d in pool:
                reps = max(1, min(6, int(round(w_map[d] / max(0.25, min_w))))) if w_map else 1
                pairs.extend([(d, d)] * reps)
            self.rng.shuffle(pairs)
            return collections.deque(pairs)

        if mode == "focus":
            anchor = pool[0]
            pairs = [(anchor, anchor)]
            for opp in pool[1:]:
                pairs.extend([(anchor, opp), (opp, anchor)])
            self.rng.shuffle(pairs)
            return collections.deque(pairs)

        pairs = []
        for i in range(len(pool)):
            for j in range(len(pool)):
                if mode == "mixed" or i != j:
                    if w_map:
                        avg_w = 0.5 * (w_map[pool[i]] + w_map[pool[j]])
                        reps = max(1, min(6, int(round(avg_w / max(0.25, min_w)))))
                        pairs.extend([(pool[i], pool[j])] * reps)
                    else:
                        pairs.append((pool[i], pool[j]))

        self.rng.shuffle(pairs)
        return collections.deque(pairs)

    def next_pair(
        self,
        pool: List[str],
        mode: str = "cross",
        deck_weights: Optional[Dict[str, float]] = None,
    ) -> Tuple[str, str]:
        with self._lock:
            if not pool:
                fallback = self._get_fallback_deck()
                return (fallback, fallback)
            if len(pool) == 1 or mode == "mirror":
                if mode == "mirror" and len(pool) > 1:
                    pass
                else:
                    return (pool[0], pool[0])

            normalized_pool = (
                [pool[0]] + sorted(d for d in pool[1:] if d != pool[0])
                if mode == "focus"
                else sorted(list(pool))
            )
            weights_key = (
                tuple((d, round(max(0.25, float(deck_weights.get(d, 1.0))), 2)) for d in normalized_pool)
                if deck_weights
                else None
            )
            cache_key = (tuple(normalized_pool), mode, weights_key)
            if getattr(self, "_current_cache_key", None) != cache_key or not self._cycle_queue:
                self._current_cache_key = cache_key
                self._current_pool = normalized_pool
                self._cycle_queue = self._generate_cycle(self._current_pool, mode=mode, deck_weights=deck_weights)

            pair = self._cycle_queue.popleft()
            self.pair_counts[pair] += 1
            return pair

    def get_stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "total_pairs_dispatched": sum(self.pair_counts.values()),
                "unique_matchups": len(self.pair_counts),
                "queue_remaining": len(self._cycle_queue),
                "pair_counts": {f"{k[0]} vs {k[1]}": v for k, v in self.pair_counts.items()},
            }
