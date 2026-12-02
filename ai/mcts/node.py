"""
ai/mcts/node.py
===============
Nó da árvore MCTS para busca AlphaZero / PUCT.
"""

import math
import threading
from typing import Dict, List, Optional, Any


class MCTSNode:
    """
    Nó da árvore MCTS.

    Atributos:
        prior        (float) : Probabilidade da POLICY HEAD para esta ação.
        visit_count  (int)   : N(s, a) — número de visitas.
        value_sum    (float) : W(s, a) — soma dos valores backpropagados.
        virtual_loss (int)   : Penalidade virtual durante seleção multi-thread.
        children     (dict)  : {action_idx: MCTSNode} — filhos ativos (chave ≥ 0)
                               e filhos pendentes de PW (chave negativa -(idx+1)).
        pending      (list)  : Fila de índices aguardando Progressive Widening.
        is_expanded  (bool)  : True se os filhos já foram criados.
        parent       (MCTSNode | None)
        action_id    (int)   : Índice da ação que levou a este nó.
        action_name  (str)   : Nome legível da ação (para logging ISMCTS).
    """

    __slots__ = (
        "prior", "visit_count", "value_sum", "virtual_loss", "availability_count",
        "children", "pending", "is_expanded", "parent", "action_id", "action_name", "state"
    )

    def __init__(
        self,
        prior: float = 1.0,
        parent: Optional["MCTSNode"] = None,
        action_id: int = 0,
        action_name: str = "",
        state: Optional[Any] = None,
    ):
        self.prior              = float(prior)
        self.visit_count        = 0
        self.value_sum          = 0.0
        self.virtual_loss       = 0
        self.availability_count = 0
        self.children: Dict[int, "MCTSNode"] = {}
        self.pending: List[int]              = []
        self.is_expanded        = False
        self.parent             = parent
        self.action_id          = action_id
        self.action_name        = action_name
        self.state              = state

    @property
    def q_value(self) -> float:
        effective_visits = self.visit_count + self.virtual_loss
        if effective_visits == 0:
            return 0.0
        return (self.value_sum - self.virtual_loss) / effective_visits

    def puct_score(
        self,
        parent_visits: int,
        c_puct: float = 1.4,
        use_availability: bool = False,
    ) -> float:
        """
        PUCT(s,a) = Q(s,a) + c_puct × P(s,a) × √N_num / (1 + N(s,a)).
        Quando use_availability=True e availability_count > 0, usa availability_count
        sob a raiz quadrada (open_spiel/algorithms/is_mcts.cc).
        """
        effective_visits = self.visit_count + self.virtual_loss
        if use_availability and self.availability_count > 0:
            numerator_visits = max(self.availability_count, 1)
        else:
            numerator_visits = max(parent_visits, 1)
        u = c_puct * self.prior * (math.sqrt(numerator_visits) / (1.0 + effective_visits))
        return self.q_value + u

    def ucb_score(
        self,
        c_puct: float,
        parent_visit_count: int,
        use_availability: bool = False,
    ) -> float:
        """PUCT(s,a) = Q(s,a) + c_puct × P(s,a) × √N(s) / (1 + N(s,a))"""
        return self.puct_score(
            parent_visits=parent_visit_count,
            c_puct=c_puct,
            use_availability=use_availability,
        )

    def __repr__(self) -> str:
        return (
            f"MCTSNode(action={self.action_id}, name='{self.action_name}', "
            f"N={self.visit_count}, Q={self.q_value:.3f}, prior={self.prior:.3f})"
        )
