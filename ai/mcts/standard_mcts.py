"""
ai/mcts/standard_mcts.py
========================
MCTSEngine (v2): Busca MCTS guiada por Rede Neural com pruning melhorado e batch evaluation.

Melhorias de Pruning (v2):
  1. Prior Threshold Pruning — elimina ramos com shaped_logit < média - 1.5σ.
  2. Progressive Widening — expande filhos gradualmente proporcional a √N.
  3. Single-Player Backpropagation — desativa inversão de sinal para árvore rasa.
  4. Batch Leaf Evaluation — todas as folhas de uma simulação são avaliadas em UM
     único forward pass batch do Value Head, em vez de ~num_sims passes individuais.
     Reduz a latência de inferência de O(num_sims) para O(1) chamadas ao PyTorch.
"""

import math
import random
import threading
from collections import OrderedDict
import numpy as np
import torch
from typing import Dict, Any, List, Optional, Tuple

from ai.model import FaBPolicyValueNetwork
from ai.logger import get_logger
from ai.mcts.state import ImmutableGameState

from .node import MCTSNode

logger = get_logger("mcts")

_GET_RISK_PROFILE_FN = None

def _resolve_risk_profile(q_val: float) -> dict:
    global _GET_RISK_PROFILE_FN
    if _GET_RISK_PROFILE_FN is None:
        from ai.policy.risk_profile import get_risk_profile
        _GET_RISK_PROFILE_FN = get_risk_profile
    return _GET_RISK_PROFILE_FN(q_val)


# ══════════════════════════════════════════════════════════════════
# CONSTANTES
# ══════════════════════════════════════════════════════════════════

def _get_c_puct() -> float:
    try:
        from config.settings import SETTINGS
        return SETTINGS.ismcts_c_puct
    except Exception as e:
        logger.warning(f"Erro em _get_c_puct: {e}. Usando fallback 1.4.")
        return 1.4


DIRICHLET_ALPHA     = 0.3    # Concentração Dirichlet (AlphaZero: 0.3)
DIRICHLET_EPSILON   = 0.25   # Peso do ruído na raiz
VIRTUAL_LOSS        = 3      # Penalidade virtual para suporte a futuro multi-thread

# Pruning — ramos com logit < média - PRIOR_PRUNE_STD * std são podados na expansão
PRIOR_PRUNE_STD     = 1.5

# Progressive Widening
PW_K                = 2.0    # Coeficiente base
PW_ALPHA            = 0.5    # Expoente (0.5 = √N)

# Mínimo de candidatos após pruning
MIN_CANDIDATES_AFTER_PRUNE = 3

# Perturbação sintética de folha — magnitude do ruído no vetor de estado
LEAF_PERTURB_SCALE  = 0.05


# ══════════════════════════════════════════════════════════════════
# MOTOR MCTS (v2 — Pruning Melhorado + Batch Leaf Evaluation)
# ══════════════════════════════════════════════════════════════════

class MCTSEngine:
    """
    Motor MCTS guiado por rede neural Policy-Value.

    Melhorias v2:
      - Prior Threshold Pruning na expansão.
      - Progressive Widening na seleção.
      - Single-Player backpropagação (sem inversão de perspectiva).
      - Batch Leaf Evaluation: todas as folhas de 1 rodada são avaliadas
        em um único forward pass batch do Value Head (O(1) chamadas GPU/CPU).
    """

    def __init__(
        self,
        model: Optional[FaBPolicyValueNetwork] = None,
        device: str = "cpu",
        c_puct: Optional[float] = None,
        single_player_tree: bool = True,
        epoch_ratio: float = 0.0,
    ):
        self.model              = model
        self.device             = device
        self.c_puct             = c_puct if c_puct is not None else _get_c_puct()
        self.single_player_tree = single_player_tree
        self.epoch_ratio        = epoch_ratio
        try:
            from config.settings import SETTINGS
            cache_cap = int(getattr(SETTINGS, "mcts_cache_size", 4096))
        except Exception:
            cache_cap = 4096
        self._obs_cache_capacity: int = max(128, cache_cap)
        self._obs_cache_lock = threading.Lock()
        self._obs_eval_cache: OrderedDict[bytes, Tuple[np.ndarray, float]] = OrderedDict()
        self.last_policy_k: np.ndarray = np.zeros(0, dtype=np.float32)

    def _get_obs_cache_key(
        self,
        state: Optional[Any] = None,
        state_vec: Optional[np.ndarray] = None,
    ) -> bytes:
        """Gera chave determinística de cache LRU para uma Observation (independe da mão oculta do oponente)."""
        if state is not None:
            try:
                from ai.env import build_observation
                return build_observation(state).cache_key()
            except Exception:
                pass
        if state_vec is not None:
            return np.round(np.asarray(state_vec, dtype=np.float32), 3).tobytes()
        return b""

    def _cache_put(self, key: bytes, value: Tuple[np.ndarray, float]) -> None:
        if not key:
            return
        with self._obs_cache_lock:
            self._obs_eval_cache[key] = value
            self._obs_eval_cache.move_to_end(key)
            while len(self._obs_eval_cache) > self._obs_cache_capacity:
                self._obs_eval_cache.popitem(last=False)

    def _cache_get(self, key: bytes) -> Optional[Tuple[np.ndarray, float]]:
        if not key:
            return None
        with self._obs_cache_lock:
            if key not in self._obs_eval_cache:
                return None
            self._obs_eval_cache.move_to_end(key)
            return self._obs_eval_cache[key]

    # ── API pública ────────────────────────────────────────────────

    def search(
        self,
        state: Dict[str, Any],
        legal_actions: List[Dict[str, Any]],
        num_simulations: int = 25,
        training_mode: bool = False,
        state_vec: Optional[np.ndarray] = None,
        adaptive_budget: bool = True,
        delta_eval: Optional[float] = None,
        is_critical: Optional[bool] = None,
    ) -> Tuple[int, np.ndarray]:
        """
        Busca MCTS com batch leaf evaluation e orçamento adaptativo.

        Fluxo:
          1. Avaliar estado raiz (1 forward pass).
          2. [Opcional] Calcular orçamento adaptativo de simulações.
          3. Expandir raiz com Prior Threshold Pruning.
          4. [Opcional] Adicionar Dirichlet na raiz (treino).
          5. Para cada simulação: Progressive Widen → Selecionar folha.
          6. Batch evaluate TODAS as folhas com 1 único forward pass.
          7. Backpropagate todos os resultados.
          8. Selecionar ação por temperatura.

        Returns:
            best_action_idx : Índice em `legal_actions` da melhor ação.
            policy_dist     : np.ndarray (32,) com distribuição de visitas.
        """
        num_legal = len(legal_actions)
        if num_legal == 0:
            self.last_policy_k = np.zeros(0, dtype=np.float32)
            return 0, np.zeros(32, dtype=np.float32)

        # ── 1. Avaliar estado raiz ─────────────────────────────────
        if state_vec is None:
            state_vec = FaBPolicyValueNetwork.extract_state_vector(state)
        priors, base_value = self._evaluate(state_vec)

        # ── Orçamento Adaptativo de MCTS ───────────────────────────
        if adaptive_budget and num_simulations > 0:
            val_uncertainty = None
            if hasattr(self.model, "predict_value_with_uncertainty"):
                try:
                    obs = None
                    if state is not None:
                        from ai.env.decision import build_observation
                        obs = build_observation(state)
                    try:
                        _, val_uncertainty = self.model.predict_value_with_uncertainty(
                            state_vec, num_samples=4, observation=obs
                        )
                    except TypeError:
                        _, val_uncertainty = self.model.predict_value_with_uncertainty(state_vec, num_samples=4)
                except Exception:
                    pass
            from .ismcts import calculate_adaptive_mcts_budget
            num_simulations = calculate_adaptive_mcts_budget(
                base_sims=num_simulations,
                legal_actions=legal_actions,
                priors=priors,
                delta_eval=delta_eval,
                state=state,
                is_critical=is_critical,
                value_uncertainty=val_uncertainty,
            )

        # ── 2. Expandir raiz com Prior Threshold Pruning ──────────
        root = MCTSNode(prior=1.0)
        self._expand(root, legal_actions, priors, state=state)

        # ── 3. Ruído Dirichlet (treino) ───────────────────────────
        if training_mode and root.children:
            self._add_dirichlet_noise(root, len(root.children) + len(root.pending))

        # ── 4. Seleção e Avaliação com Memoização 1-Ply ───────────────
        # ponytail: a árvore FaB opera em profundidade 1 determinística.
        # Avaliar os filhos (ativos + pending) em lote único e reaproveitar os valores
        # preserva rigorosamente a distribuição de visitas do PUCT com 1 único forward pass.
        all_candidates = list(root.children.values())
        leaf_vals = self._batch_evaluate_leaves(
            root_state_vec=state_vec,
            nodes=all_candidates,
            base_value=base_value,
            state=state,
            legal_actions=legal_actions,
        )
        vals_map = {c.action_id: val for c, val in zip(all_candidates, leaf_vals)}

        for sim_idx in range(num_simulations):
            self._progressive_widen(root, sim_idx)
            node = self._select(root)
            self._backpropagate(node, vals_map.get(node.action_id, base_value))

        # ── 7. Distribuição de visitas e seleção de ação ─────────
        policy_dist = np.zeros(32, dtype=np.float32)
        policy_k = np.zeros(num_legal, dtype=np.float32)
        total_visits = sum(
            c.visit_count for k, c in root.children.items() if k >= 0
        )
        if total_visits == 0:
            active = [k for k in root.children if k >= 0]
            for idx in active:
                policy_dist[idx % 32] = 1.0 / max(len(active), 1)
            policy_k.fill(1.0 / num_legal)
        else:
            for idx, child in root.children.items():
                if 0 <= idx < num_legal:
                    act_mode = legal_actions[idx].get("mode", 99)
                    dist_idx = min(act_mode, 31) if act_mode < 32 else (act_mode % 32)
                    policy_dist[dist_idx] += child.visit_count / total_visits
                    policy_k[idx] = child.visit_count / total_visits

        k_sum = float(policy_k.sum())
        if k_sum > 0:
            policy_k /= k_sum
        else:
            policy_k.fill(1.0 / num_legal)
        self.last_policy_k = policy_k

        best_idx = self._select_action(
            root,
            legal_actions,
            training_mode,
            step_count=int(state.get("turnNo", state.get("currentTurn", state.get("step_count", 0))) or 0) if isinstance(state, (dict, ImmutableGameState)) else 0,
        )
        return best_idx, policy_dist

    # ── Avaliação ──────────────────────────────────────────────────

    def _evaluate(self, state_vec: np.ndarray) -> Tuple[np.ndarray, float]:
        """Avalia estado raiz. Retorna priors uniformes e value=0 sem modelo."""
        if self.model is None:
            return np.ones(32, dtype=np.float32) / 32.0, 0.0
        try:
            priors, value = self.model.predict_state(state_vec, self.device)
            return priors, value
        except Exception as e:
            logger.warning(f"Erro na avaliação da rede: {e}. Usando fallback.")
            return np.ones(32, dtype=np.float32) / 32.0, 0.0

    def _batch_evaluate_leaves(
        self,
        root_state_vec: np.ndarray,
        nodes: List[MCTSNode],
        base_value: float,
        state: Optional[Any] = None,
        legal_actions: Optional[List[Dict[str, Any]]] = None,
        world_seed: int = 0,
    ) -> List[float]:
        """
        Avalia todas as folhas selecionadas em UM ÚNICO forward pass batch.
        Reaproveita projeções determinísticas de folhas idênticas via cache de action_id.
        """
        if not nodes:
            return []

        if self.model is None:
            return [
                base_value * (0.97 ** self._node_depth(node))
                for node in nodes
            ]

        try:
            if state is not None and not isinstance(state, ImmutableGameState):
                state = ImmutableGameState(state)

            from ai.game_simulator import GameSimulator

            cache: Dict[int, Tuple[Any, int]] = {}
            unique_vecs = []
            slot_map = []

            for node in nodes:
                aid = node.action_id
                if aid not in cache:
                    if state is not None and legal_actions and 0 <= aid < len(legal_actions):
                        try:
                            next_state, leaf_vec = GameSimulator.simulate_step(state, legal_actions[aid])
                        except Exception:
                            rng = np.random.default_rng(seed=(aid + 1 + world_seed * 1000) % (2**31))
                            noise = rng.normal(0.0, LEAF_PERTURB_SCALE, size=root_state_vec.shape).astype(np.float32)
                            leaf_vec = np.clip(root_state_vec + noise, 0.0, 1.0)
                            next_state = None
                    else:
                        rng = np.random.default_rng(seed=(aid + 1 + world_seed * 1000) % (2**31))
                        noise = rng.normal(0.0, LEAF_PERTURB_SCALE, size=root_state_vec.shape).astype(np.float32)
                        leaf_vec = np.clip(root_state_vec + noise, 0.0, 1.0)
                        next_state = None

                    slot_idx = len(unique_vecs)
                    unique_vecs.append(leaf_vec)
                    cache[aid] = (next_state, slot_idx)

                next_st, s_idx = cache[aid]
                if next_st is not None:
                    node.state = next_st
                slot_map.append(s_idx)

            # Batch: shape (num_unique_actions, state_dim)
            batch = np.stack(unique_vecs, axis=0)

            if getattr(self.model, "training", False) and hasattr(self.model, "eval"):
                self.model.eval()

            with torch.inference_mode():
                values_flat = None
                # Se o modelo implementar predict_states_from_nodes ou aceitar lista de estados
                if hasattr(self.model, "predict_simulated_states"):
                    # Mapeia slots ordenados para os estados correspondentes
                    slot_states = [None] * len(unique_vecs)
                    for aid, (st, s_idx) in cache.items():
                        slot_states[s_idx] = st
                    values_flat = self.model.predict_simulated_states(slot_states)
                elif hasattr(self.model, "predict_observation_values"):
                    slot_states = [None] * len(unique_vecs)
                    for _, (st, s_idx) in cache.items():
                        slot_states[s_idx] = st
                    valid_idxs = [i for i, st in enumerate(slot_states) if st is not None]
                    if valid_idxs:
                        valid_states = [slot_states[i] for i in valid_idxs]
                        valid_vals = self.model.predict_observation_values(valid_states, device=self.device)
                        if len(valid_idxs) == len(unique_vecs):
                            values_flat = [float(v) for v in valid_vals]
                        else:
                            values_flat = [base_value] * len(unique_vecs)
                            for i, v in zip(valid_idxs, valid_vals):
                                values_flat[i] = float(v)

                if values_flat is None:
                    if not isinstance(self.model, torch.nn.Module) and hasattr(self.model, "predict_states"):
                        _, values = self.model.predict_states(batch, self.device)
                        values_flat = np.asarray(values).flatten().tolist()
                    else:
                        if hasattr(self.model, "to") and isinstance(self.model, torch.nn.Module):
                            x = torch.from_numpy(batch).float().to(self.device)
                        else:
                            x = torch.from_numpy(batch).float()
                        out = self.model(x)
                        if isinstance(out, (tuple, list)) and len(out) == 3:
                            _, values, _ = out
                        elif isinstance(out, (tuple, list)) and len(out) == 2:
                            _, values = out
                        else:
                            values = out

                        if hasattr(values, "cpu"):
                            values_flat = values.cpu().numpy().flatten().tolist()
                        elif isinstance(values, np.ndarray):
                            values_flat = values.flatten().tolist()
                        else:
                            values_flat = list(values)

            return [values_flat[s_idx] for s_idx in slot_map]

        except Exception:
            # Fallback: desconto por profundidade (nunca trava o bot)
            return [
                base_value * (0.97 ** self._node_depth(node))
                for node in nodes
            ]

    # ── Expansão com Prior Threshold Pruning ───────────────────────

    def _has_pointer_evaluate_decision(self) -> bool:
        if self.model is None:
            return False
        if isinstance(self.model, torch.nn.Module) and hasattr(self.model, "evaluate_decision"):
            return True
        return "evaluate_decision" in type(self.model).__dict__

    def _expand(
        self,
        node: MCTSNode,
        legal_actions: List[Dict[str, Any]],
        priors: np.ndarray,
        state: Optional[Any] = None,
    ) -> None:
        """
        Expande o nó com Prior Threshold Pruning e Progressive Widening.

        1. Calcula shaped_logit = log(p_neural) + score_tático / 2.5 para cada ação.
        2. Poda ramos com logit < média - 1.5σ (preserva mínimo MIN_CANDIDATES_AFTER_PRUNE).
        3. Softmax sobre sobreviventes → priors ajustados.
        4. Filhos imediatos: top PW_K candidatos; restante em `pending` para PW.
        """
        if node.is_expanded:
            return

        active_priors = priors
        used_pointer_priors = False
        if state is not None and self._has_pointer_evaluate_decision() and len(legal_actions) > 0:
            try:
                from ai.env import build_decision
                dec = build_decision(state, candidates=legal_actions, include_pass=False)
                if len(dec.legal_actions) == len(legal_actions):
                    ck = self._get_obs_cache_key(state=state) + f":k={len(legal_actions)}".encode()
                    cached = self._cache_get(ck)
                    if cached is not None and len(cached[0]) == len(legal_actions):
                        active_priors = cached[0]
                        used_pointer_priors = True
                    else:
                        p_k, v_k = self.model.evaluate_decision(dec, device=self.device)
                        if isinstance(p_k, np.ndarray) and len(p_k) == len(legal_actions):
                            active_priors = p_k
                            used_pointer_priors = True
                            self._cache_put(ck, (p_k, float(v_k)))
            except Exception:
                pass
        elif isinstance(active_priors, np.ndarray) and len(active_priors) == len(legal_actions) and len(legal_actions) != 32:
            used_pointer_priors = True

        epoch_ratio = float(getattr(self, "epoch_ratio", 0.0))
        shaping_temp = 2.5 + (7.5 * max(0.0, min(1.0, epoch_ratio)))

        raw_scores = []
        for idx, action in enumerate(legal_actions):
            if used_pointer_priors and idx < len(active_priors):
                p_neural = max(1e-6, float(active_priors[idx]))
            else:
                mode = int(action.get("mode", 99) or 99)
                slot_idx = action.get("slot_idx", action.get("idx", action.get("card_index", None)))
                if mode == 27 and slot_idx is not None:
                    try:
                        dist_idx = int(slot_idx) % max(1, len(active_priors))
                    except (ValueError, TypeError):
                        dist_idx = min(mode, 31) if mode < 32 else (mode % 32)
                else:
                    dist_idx = min(mode, 31) if mode < 32 else (mode % 32)
                p_neural = max(1e-6, float(active_priors[dist_idx % max(1, len(active_priors))])) if len(active_priors) > 0 else 1e-6
            t_score  = float(action.get("score", 0.0))
            shaping_offset = t_score / shaping_temp
            if used_pointer_priors:
                shaping_offset = max(-3.0, min(3.0, shaping_offset))
            shaped   = np.log(p_neural) + shaping_offset
            raw_scores.append((idx, shaped, action.get("name", str(idx))))

        # ── Prior Threshold Pruning ──────────────────────────────
        logits_arr = np.array([s for _, s, _ in raw_scores], dtype=np.float32)
        mean_l = float(logits_arr.mean())
        std_l  = float(logits_arr.std()) if len(logits_arr) > 1 else 1.0
        threshold = mean_l - PRIOR_PRUNE_STD * std_l

        survivors = [(i, s, n) for i, s, n in raw_scores if s >= threshold]
        pruned    = [(i, s, n) for i, s, n in raw_scores if s <  threshold]

        if len(survivors) < MIN_CANDIDATES_AFTER_PRUNE and pruned:
            pruned.sort(key=lambda x: x[1], reverse=True)
            needed = MIN_CANDIDATES_AFTER_PRUNE - len(survivors)
            survivors.extend(pruned[:needed])
            pruned = pruned[needed:]

        # ── Softmax estável sobre sobreviventes ──────────────────
        surv_logits = np.array([s for _, s, _ in survivors], dtype=np.float32)
        surv_logits -= surv_logits.max()
        exp_s = np.exp(surv_logits)
        norm_priors = exp_s / max(1e-9, exp_s.sum())

        # ── Criar nós: top PW_K ativos, restante em pending ──────
        initial_active = max(1, min(int(PW_K), len(survivors)))
        survivors_sorted = sorted(
            zip(norm_priors, survivors),
            key=lambda x: x[0],
            reverse=True,
        )

        for rank, (p_val, (idx, _, name)) in enumerate(survivors_sorted):
            child = MCTSNode(prior=float(p_val), parent=node, action_id=idx, action_name=name)
            if rank < initial_active:
                node.children[idx] = child
            else:
                node.pending.append(idx)
                node.children[-(idx + 1)] = child   # Guarda com chave negativa até PW liberar

        node.is_expanded = True

    # ── Progressive Widening ───────────────────────────────────────

    def _progressive_widen(self, root: MCTSNode, sim_idx: int) -> None:
        """Libera filhos pendentes de acordo com floor(PW_K × sim_idx^PW_ALPHA)."""
        if not root.pending:
            return
        current = len([k for k in root.children if k >= 0])
        target  = max(current, int(PW_K * max(sim_idx, 1) ** PW_ALPHA))
        while root.pending and len([k for k in root.children if k >= 0]) < target:
            next_idx = root.pending.pop(0)
            neg_key  = -(next_idx + 1)
            if neg_key in root.children:
                child = root.children.pop(neg_key)
                root.children[next_idx] = child

    # ── Dirichlet ─────────────────────────────────────────────────

    def _add_dirichlet_noise(self, root: MCTSNode, n_actions: int) -> None:
        """Adiciona ruído de Dirichlet na raiz (apenas no modo de treinamento)."""
        valid_keys = [k for k in root.children.keys() if k >= 0]
        n = len(valid_keys)
        if n == 0:
            return
        
        # Dirichlet calibrado para FaB: alpha = min(1.5, 3.0 / max(1, n)), eps = 0.15
        eps = 0.15
        alpha_val = min(1.5, 3.0 / max(1, n))
        alpha = np.full(n, alpha_val, dtype=np.float32)
        try:
            noise = np.random.dirichlet(alpha)
        except Exception:
            return
        active = [root.children[k] for k in valid_keys]
        for i, child in enumerate(active):
            if i < len(noise):
                child.prior = (
                    (1.0 - eps) * child.prior
                    + eps * float(noise[i])
                )

    # ── Seleção PUCT ──────────────────────────────────────────────

    def _select(self, root: MCTSNode, sim_idx: int = 0) -> MCTSNode:
        """Desce a árvore por PUCT considerando apenas filhos ativos (chave ≥ 0)."""
        risk_profile = _resolve_risk_profile(root.q_value)
        eff_c_puct = self.c_puct * risk_profile.get("c_puct_scale", 1.0)

        node = root
        path = [node]
        while node.is_expanded and any(k >= 0 for k in node.children):
            best_score, best_child = -float("inf"), None
            parent_visits = node.visit_count + node.virtual_loss
            for key, child in node.children.items():
                if key < 0:
                    continue
                score = child.ucb_score(eff_c_puct, parent_visits)
                if score > best_score:
                    best_score = score
                    best_child = child
            if best_child is None:
                break
            node = best_child
            path.append(node)
        for n in path:
            n.virtual_loss += VIRTUAL_LOSS
        return node

    # ── Backpropagação ────────────────────────────────────
    def _backpropagate(self, node: MCTSNode, value: float) -> None:
        """
        Sobe a árvore atualizando visit_count e value_sum.

        single_player_tree=True (padrão FaB): não inverte perspectiva.
          A árvore tem profundidade 1 — representa escolhas do bot, não alternância.
        single_player_tree=False (AlphaZero clássico): inverte a cada nível.
        """
        curr = node
        sign = 1.0
        while curr is not None:
            curr.virtual_loss = max(0, curr.virtual_loss - VIRTUAL_LOSS)
            curr.visit_count += 1
            curr.value_sum   += value * sign
            if not self.single_player_tree:
                sign *= -1.0
            curr = curr.parent

    # ── Seleção de Ação Final ─────────────────────────────────────

    def _select_action(
        self,
        root: MCTSNode,
        legal_actions: List[Dict[str, Any]],
        training_mode: bool,
        step_count: int = 0,
    ) -> int:
        active = {k: v for k, v in root.children.items() if k >= 0}
        if not active:
            return 0
        indices = list(active.keys())
        visits  = np.array([active[i].visit_count for i in indices], dtype=np.float64)
        if training_mode:
            total = visits.sum()
            if total > 0:
                try:
                    from config.settings import SETTINGS
                    decay_steps = int(getattr(SETTINGS, "exploration_decay_steps", 10))
                except Exception:
                    decay_steps = 10
                if step_count > decay_steps:
                    max_v = visits.max()
                    visits_scaled = np.power(visits / max_v, 1.0 / 0.15) if max_v > 0 else visits
                else:
                    visits_scaled = visits
                s_total = visits_scaled.sum()
                if s_total > 0:
                    probs = visits_scaled / s_total
                    return indices[int(np.random.choice(len(indices), p=probs))]
        return indices[int(np.argmax(visits))]

    @staticmethod
    def _node_depth(node: MCTSNode) -> int:
        depth = 0
        curr  = node
        while curr.parent is not None:
            depth += 1
            curr   = curr.parent
        return depth
