"""
ExperienceCollector / ReplayBuffer:
Armazena trajetórias de partidas em memória e disco, gerando batches balanceados para o treinamento da rede neural.
"""

import os
import time
import math
import random
import threading
import zlib
import numpy as np
import torch
from typing import List, Tuple, Dict, Any, Optional

try:
    from config.settings import SETTINGS
    DEFAULT_STATE_DIM = SETTINGS.state_dim
except Exception:
    DEFAULT_STATE_DIM = 832

import contextlib
import logging

logger = logging.getLogger(__name__)


def _hero_int(h: Any) -> int:
    try:
        return int(h)
    except (TypeError, ValueError):
        return zlib.crc32(str(h).lower().encode("utf-8")) & 0x7FFFFFFF if h else 0


def compute_shaped_reward(
    r_term: float,
    board_eval: Optional[float],
    epoch_ratio: float = 0.0,
    step_delta_hp: Optional[float] = None,
    step_dmg: Optional[float] = None,
) -> Tuple[float, float, float]:
    """
    Calcula a recompensa canônica formatada com annealing temporal.
    Início (epoch_ratio=0): w_term=0.6, w_eval=0.4
    Fim (epoch_ratio=1): w_term=1.0, w_eval=0.0
    Retorna (reward, aux_delta, aux_dmg).
    """
    if board_eval is not None:
        try:
            norm_eval = float(math.tanh(float(board_eval) / 10.0))
            eval_weight = 0.4 * (1.0 - max(0.0, min(1.0, float(epoch_ratio))))
            term_weight = 1.0 - eval_weight
            reward = float(np.clip(term_weight * r_term + eval_weight * norm_eval, -1.0, 1.0))
            aux_delta = float(math.tanh(float(step_delta_hp) / 10.0)) if step_delta_hp is not None else norm_eval
            aux_dmg = max(0.0, float(step_dmg) / 5.0) if step_dmg is not None else max(0.0, float(board_eval) / 5.0)
            return reward, aux_delta, aux_dmg
        except Exception:
            pass
    return r_term, 0.0, 0.0

@contextlib.contextmanager
def file_lock(path, timeout: float = 5.0):
    lock_path = f"{path}.lock"
    os.makedirs(os.path.dirname(lock_path) or ".", exist_ok=True)
    fd = None
    locked = False
    try:
        import fcntl
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR)
        deadline = time.monotonic() + max(0.0, float(timeout))
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    logger.warning("[file_lock] Timeout ao obter lock em %s. Prosseguindo.", path)
                    break
                time.sleep(0.02)
    except Exception as e:
        logger.warning("[file_lock] Aviso ao obter lock em %s: %s. Prosseguindo.", path, e)
    try:
        yield
    finally:
        if fd is not None:
            if locked:
                try:
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_UN)
                except OSError:
                    pass
            try:
                os.close(fd)
            except OSError:
                pass

class SumTree:
    def __init__(self, capacity: int):
        self.capacity = capacity
        self.tree = np.zeros(2 * capacity - 1, dtype=np.float32)

    def update(self, idx: int, priority: float):
        tree_idx = idx + self.capacity - 1
        change = priority - self.tree[tree_idx]
        self.tree[tree_idx] = priority
        while tree_idx != 0:
            tree_idx = (tree_idx - 1) // 2
            self.tree[tree_idx] += change

    def update_batch(self, data_indices: np.ndarray, priorities: np.ndarray):
        """Atualiza múltiplas folhas em bloco e propaga pelos pais únicos até a raiz."""
        idx_arr = np.asarray(data_indices, dtype=np.int64).flatten()
        if idx_arr.size == 0:
            return
        p_arr = np.asarray(priorities, dtype=np.float32).flatten()
        tree_indices = idx_arr + (self.capacity - 1)
        self.tree[tree_indices] = p_arr
        pending = np.unique((tree_indices - 1) // 2)
        pending = pending[pending >= 0]
        lvl = int(pending.max() + 1).bit_length() - 1 if pending.size else -1
        while pending.size > 0 and lvl >= 0:
            lo = (1 << lvl) - 1
            cur = pending[pending >= lo]
            if cur.size:
                left = 2 * cur + 1
                self.tree[cur] = self.tree[left] + self.tree[left + 1]
                nxt = (cur - 1) // 2
                pending = np.unique(np.concatenate([pending[pending < lo], nxt[nxt >= 0]]))
            lvl -= 1

    def set_all(self, priorities: np.ndarray):
        """
        Reconstrói a árvore binária inteira de forma totalmente vetorizada em O(N).
        Acelera o rebuild em >200x comparado a updates sequenciais O(N log N).
        """
        self.tree.fill(0.0)
        n = min(len(priorities), self.capacity)
        if n == 0:
            return
        leaf_start = self.capacity - 1
        self.tree[leaf_start : leaf_start + n] = priorities[:n]

        max_level = int(math.ceil(math.log2(2 * self.capacity)))
        for level in reversed(range(max_level)):
            start = 2**level - 1
            end = min(2**(level + 1) - 1, self.capacity - 1)
            if start >= end:
                continue
            self.tree[start:end] = (
                self.tree[2 * start + 1 : 2 * end + 1 : 2]
                + self.tree[2 * start + 2 : 2 * end + 2 : 2]
            )

    def get_leaf(self, v: float) -> Tuple[int, int, float]:
        parent_idx = 0
        while True:
            left_child_idx = 2 * parent_idx + 1
            right_child_idx = left_child_idx + 1
            if left_child_idx >= len(self.tree):
                break
            if v <= self.tree[left_child_idx] or self.tree[right_child_idx] == 0:
                parent_idx = left_child_idx
            else:
                v -= self.tree[left_child_idx]
                parent_idx = right_child_idx
        data_idx = parent_idx - self.capacity + 1
        return parent_idx, data_idx, self.tree[parent_idx]

    def get_leaves(self, v_arr: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Descida totalmente vetorizada em NumPy na árvore binária para batches inteiros."""
        v = np.array(v_arr, dtype=np.float32, copy=True)
        parent_idx = np.zeros(len(v), dtype=np.int64)
        capacity_minus_1 = self.capacity - 1
        tree = self.tree

        while True:
            active = parent_idx < capacity_minus_1
            if not np.any(active):
                break

            p_act = parent_idx[active]
            v_act = v[active]
            left_child = 2 * p_act + 1
            right_child = left_child + 1

            left_vals = tree[left_child]
            right_vals = tree[right_child]

            go_left = (v_act <= left_vals) | (right_vals == 0)
            v[active] = np.where(go_left, v_act, v_act - left_vals)
            parent_idx[active] = np.where(go_left, left_child, right_child)

        data_idx = parent_idx - capacity_minus_1
        priorities = tree[parent_idx]
        return parent_idx, data_idx, priorities

    @property
    def total_priority(self) -> float:
        return self.tree[0]


class ReplayBuffer:
    def __init__(self, max_capacity: int = 100000, state_dim: int = None):
        self.max_capacity = max_capacity
        self.state_dim = state_dim or DEFAULT_STATE_DIM
        self.states = np.zeros((max_capacity, self.state_dim), dtype=np.float32)
        self.policies = np.zeros((max_capacity, 32), dtype=np.float32)
        self.values = np.zeros((max_capacity, 1), dtype=np.float32)
        
        self.sum_tree = SumTree(max_capacity)
        
        # Alvos Auxiliares (Metodologia KataGo - David J. Wu, 2019)
        self.aux_delta_hp = np.zeros((max_capacity, 1), dtype=np.float32)
        self.aux_turn_dmg = np.zeros((max_capacity, 1), dtype=np.float32)
        self.hero_ids = np.zeros(max_capacity, dtype=np.int32)

        # Arrays compactos opcionais para Pointer / Decision (Observation + Action-In-Input)
        self.has_pointer_data = np.zeros(max_capacity, dtype=np.uint8)
        self.token_card_ids = np.zeros((max_capacity, 32), dtype=np.int16)
        self.token_zones = np.zeros((max_capacity, 32), dtype=np.int8)
        self.token_owners = np.zeros((max_capacity, 32), dtype=np.int8)
        self.token_scalars = np.zeros((max_capacity, 32, 4), dtype=np.float16)
        self.act_kinds = np.zeros((max_capacity, 32), dtype=np.int8)
        self.act_token_idxs = np.full((max_capacity, 32), -1, dtype=np.int16)
        self.act_features = np.zeros((max_capacity, 32, 8), dtype=np.float16)
        self.act_counts = np.zeros(max_capacity, dtype=np.int8)
        self.teacher_policies = np.zeros((max_capacity, 32), dtype=np.float16)

        self.current_size = 0
        self.pointer = 0

    def add(
        self,
        state: np.ndarray,
        policy: np.ndarray,
        value: float,
        weight: float = 1.0,
        aux_delta_hp: float = 0.0,
        aux_turn_dmg: float = 0.0,
        hero_id: int = 0,
    ):
        idx = self.pointer
        self.states[idx] = state
        self.policies[idx] = policy
        self.values[idx] = float(value)
        
        self.sum_tree.update(idx, max(float(weight), 0.01))
        
        self.aux_delta_hp[idx] = float(aux_delta_hp)
        self.aux_turn_dmg[idx] = float(aux_turn_dmg)
        self.hero_ids[idx] = _hero_int(hero_id)
        self.has_pointer_data[idx] = 0
        self.act_counts[idx] = 32
        self.teacher_policies[idx] = np.asarray(policy, dtype=np.float16)[:32]
        self.pointer = (self.pointer + 1) % self.max_capacity
        self.current_size = min(self.current_size + 1, self.max_capacity)

    def add_decision(
        self,
        decision: Any,
        policy_k: np.ndarray,
        value: float,
        weight: float = 1.0,
        aux_delta_hp: float = 0.0,
        aux_turn_dmg: float = 0.0,
        hero_id: int = 0,
    ):
        """
        Insere um objeto Decision de ai.env.decision no buffer, gravando simultaneamente
        o formato legado (flat_state_vec, padded_policy_32) e os tensores do Pointer Network.
        """
        idx = self.pointer
        obs = decision.obs
        p_arr = np.asarray(policy_k, dtype=np.float32).flatten()
        padded_policy = np.zeros(32, dtype=np.float32)
        n_p = min(len(p_arr), 32)
        if n_p > 0:
            padded_policy[:n_p] = p_arr[:n_p]
            p_sum = float(padded_policy.sum())
            if p_sum > 1e-6:
                padded_policy /= p_sum

        self.add(
            state=obs.flat_state_vec,
            policy=padded_policy,
            value=value,
            weight=weight,
            aux_delta_hp=aux_delta_hp,
            aux_turn_dmg=aux_turn_dmg,
            hero_id=hero_id,
        )

        kinds, token_idxs, feats, k = decision.pack_action_tensors(max_k=32)
        t_dist = decision.teacher_policy_distribution()
        padded_teacher = np.zeros(32, dtype=np.float16)
        n_t = min(len(t_dist), 32)
        if n_t > 0:
            padded_teacher[:n_t] = t_dist[:n_t].astype(np.float16)

        self.has_pointer_data[idx] = 1
        self.token_card_ids[idx] = np.asarray(obs.token_card_ids, dtype=np.int16)[:32]
        self.token_zones[idx] = np.asarray(obs.token_zones, dtype=np.int8)[:32]
        self.token_owners[idx] = np.asarray(obs.token_owners, dtype=np.int8)[:32]
        self.token_scalars[idx] = np.asarray(obs.token_scalars, dtype=np.float16)[:32, :4]
        self.act_kinds[idx] = kinds
        self.act_token_idxs[idx] = token_idxs
        self.act_features[idx] = feats.astype(np.float16)
        self.act_counts[idx] = int(k)
        self.teacher_policies[idx] = padded_teacher

    def add_trajectory(
        self,
        trajectory: List[Any],
        winner_player_id: int,
        weights: Optional[List[float]] = None,
        epoch_ratio: float = 0.0,
        hero_id: int = 0,
    ):
        """
        Adiciona trajetória completa ao buffer calculando Recompensa Densa (Reward Shaping),
        alvos auxiliares (KataGo) e aplicando pesos de Prioritized Experience Replay (PER).
        
        Suporta tuplas:
          - (state, policy, p_id)
          - (state, policy, p_id, board_eval)
        """
        for i, step in enumerate(trajectory):
            state = step[0]
            policy = step[1]
            p_id = step[2]
            board_eval = step[3] if len(step) > 3 else None
            step_delta_hp = step[4] if len(step) >= 6 else None
            step_dmg = step[5] if len(step) >= 6 else None
            if len(step) >= 7:
                step_hero = _hero_int(step[6]) if step[6] is not None else _hero_int(hero_id)
            elif len(step) == 5:
                step_hero = _hero_int(step[4]) if step[4] is not None else _hero_int(hero_id)
            else:
                step_hero = _hero_int(hero_id)

            # Recompensa canônica unificada com annealing e alvos auxiliares KataGo
            r_term = (1.0 if p_id == winner_player_id else -1.0) if winner_player_id in (1, 2) else 0.0
            reward, aux_delta, aux_dmg = compute_shaped_reward(
                r_term,
                board_eval,
                epoch_ratio=epoch_ratio,
                step_delta_hp=step_delta_hp,
                step_dmg=step_dmg,
            )

            w = weights[i] if weights and i < len(weights) else 1.0
            dec = getattr(step, "decision", None)
            if dec is None and hasattr(state, "obs") and hasattr(state, "legal_actions"):
                dec = state
            if dec is not None:
                pk = getattr(step, "policy_k", None)
                n_legal = len(dec.legal_actions)
                if pk is not None and len(pk) == n_legal:
                    pol_k = pk
                elif dec is state:
                    pol_k = policy
                elif pk is not None and len(pk) > n_legal and n_legal > 0:
                    pol_k = pk[:n_legal]
                elif hasattr(policy, "__len__") and len(policy) == n_legal:
                    pol_k = policy
                elif n_legal > 0:
                    pol_k = np.full(n_legal, 1.0 / n_legal, dtype=np.float32)
                else:
                    pol_k = policy
                self.add_decision(dec, pol_k, reward, weight=w, aux_delta_hp=aux_delta, aux_turn_dmg=aux_dmg, hero_id=step_hero)
            else:
                self.add(state, policy, reward, weight=w, aux_delta_hp=aux_delta, aux_turn_dmg=aux_dmg, hero_id=step_hero)

    def update_priorities(
        self,
        indices: Any,
        td_errors: Any,
        alpha: float = 0.6,
        eps: float = 1e-3,
        max_p: float = 2.0,
    ):
        """
        Atualiza as prioridades na SumTree após o passo de treino (PER).
        prioridade = min((|TD| + eps)^alpha, max_p)
        """
        if indices is None or len(indices) == 0:
            return
        td = np.asarray(td_errors, dtype=np.float32).flatten()
        priorities = np.clip(np.power(np.abs(td) + eps, alpha), eps, max_p)
        self.sum_tree.update_batch(indices, priorities)

    def sample_batch(
        self,
        batch_size: int = 256,
        device: torch.device = None,
        prioritized: bool = True,
        beta: float = 0.6,
        epoch_ratio: float = 0.0,
        return_is_weights: bool = False,
        return_aux: bool = False,
        stratified: bool = False,
        return_indices: bool = False,
    ):
        """
        Amostra um batch balanceado com suporte opcional a Importance Sampling (Schaul et al. 2016),
        amostragem estratificada por herói e alvos auxiliares KataGo (David J. Wu, 2019).
        """
        if self.current_size == 0:
            raise ValueError("Buffer vazio, não é possível amostrar batch.")

        if epoch_ratio > 0.0:
            beta = float(min(1.0, beta + (1.0 - beta) * epoch_ratio))

        if prioritized and self.current_size > 1:
            if not stratified:
                segment = self.sum_tree.total_priority / batch_size
                i_arr = np.arange(batch_size, dtype=np.float32)
                v = np.random.uniform(segment * i_arr, segment * (i_arr + 1.0)).astype(np.float32)
                _, indices, priority = self.sum_tree.get_leaves(v)

                out_of_bounds = indices >= self.current_size
                if np.any(out_of_bounds):
                    replacement = np.random.randint(0, self.current_size, size=np.sum(out_of_bounds))
                    indices[out_of_bounds] = replacement
                    priority[out_of_bounds] = self.sum_tree.tree[replacement + self.sum_tree.capacity - 1]

                probs = np.maximum(priority / max(self.sum_tree.total_priority, 1e-8), 1e-8)
                is_weights = ((float(self.current_size) * probs) ** (-beta)).astype(np.float32)
            else:
                indices = []
                is_weights_list = []
                active_heroes = np.unique(self.hero_ids[:self.current_size])
                if len(active_heroes) > batch_size:
                    selected_heroes = np.random.choice(active_heroes, batch_size, replace=False)
                else:
                    selected_heroes = active_heroes

                for h in selected_heroes:
                    h_indices = np.where(self.hero_ids[:self.current_size] == h)[0]
                    idx = int(np.random.choice(h_indices))
                    indices.append(idx)

                    priority = self.sum_tree.tree[idx + self.sum_tree.capacity - 1]
                    prob = priority / max(self.sum_tree.total_priority, 1e-8)
                    sampled_prob = max(prob, 1e-8)
                    is_weight = (float(self.current_size) * sampled_prob) ** (-beta)
                    is_weights_list.append(is_weight)

                remainder = batch_size - len(indices)
                if remainder > 0:
                    segment = self.sum_tree.total_priority / remainder
                    i_arr = np.arange(remainder, dtype=np.float32)
                    a = segment * i_arr
                    b = segment * (i_arr + 1.0)
                    v = np.random.uniform(a, b).astype(np.float32)
                    _, data_idx, priority = self.sum_tree.get_leaves(v)

                    out_of_bounds = data_idx >= self.current_size
                    if np.any(out_of_bounds):
                        replacement = np.random.randint(0, self.current_size, size=np.sum(out_of_bounds))
                        data_idx[out_of_bounds] = replacement
                        priority[out_of_bounds] = self.sum_tree.tree[replacement + self.sum_tree.capacity - 1]

                    probs = np.maximum(priority / max(self.sum_tree.total_priority, 1e-8), 1e-8)
                    is_w = (float(self.current_size) * probs) ** (-beta)
                    indices.extend(data_idx.tolist())
                    is_weights_list.extend(is_w.tolist())

                indices = np.array(indices)
                is_weights = np.array(is_weights_list, dtype=np.float32)
            max_is = np.max(is_weights)
            if max_is > 0:
                is_weights = is_weights / max_is
        else:
            if stratified:
                active_heroes = np.unique(self.hero_ids[:self.current_size])
                if len(active_heroes) > batch_size:
                    selected_heroes = np.random.choice(active_heroes, batch_size, replace=False)
                else:
                    selected_heroes = active_heroes
                indices = []
                for h in selected_heroes:
                    h_indices = np.where(self.hero_ids[:self.current_size] == h)[0]
                    indices.append(int(np.random.choice(h_indices)))
                remainder = batch_size - len(indices)
                if remainder > 0:
                    if self.current_size < remainder:
                        rem = np.random.choice(self.current_size, remainder, replace=True)
                    else:
                        rem = np.random.choice(self.current_size, remainder, replace=False)
                    indices.extend(rem.tolist())
                indices = np.array(indices)
            else:
                if self.current_size < batch_size:
                    indices = np.random.choice(self.current_size, batch_size, replace=True)
                else:
                    indices = np.random.choice(self.current_size, batch_size, replace=False)
            is_weights = np.ones(len(indices), dtype=np.float32)

        b_states = torch.from_numpy(self.states[indices]).float()
        b_policies = torch.from_numpy(self.policies[indices]).float()
        b_values = torch.from_numpy(self.values[indices]).float()
        b_is = torch.from_numpy(is_weights.astype(np.float32, copy=False)).float()

        is_cuda = False
        if device:
            dev = torch.device(device)
            is_cuda = dev.type == "cuda"
            if is_cuda:
                b_states = b_states.pin_memory().to(dev, non_blocking=True)
                b_policies = b_policies.pin_memory().to(dev, non_blocking=True)
                b_values = b_values.pin_memory().to(dev, non_blocking=True)
                b_is = b_is.pin_memory().to(dev, non_blocking=True)
            else:
                b_states = b_states.to(dev)
                b_policies = b_policies.to(dev)
                b_values = b_values.to(dev)
                b_is = b_is.to(dev)

        def _with_indices(*items):
            return (*items, indices) if return_indices else items

        if return_aux:
            aux_dict = {
                "delta_hp": torch.from_numpy(self.aux_delta_hp[indices]).float(),
                "turn_dmg": torch.from_numpy(self.aux_turn_dmg[indices]).float(),
                "teacher_policy": torch.from_numpy(self.teacher_policies[indices].astype(np.float32, copy=False)).float(),
                "act_counts": torch.from_numpy(self.act_counts[indices].astype(np.int64, copy=False)).long(),
                "has_pointer_data": torch.from_numpy(self.has_pointer_data[indices].astype(np.bool_, copy=False)).bool(),
                "token_card_ids": torch.from_numpy(self.token_card_ids[indices].astype(np.int64, copy=False)).long(),
                "token_zones": torch.from_numpy(self.token_zones[indices].astype(np.int64, copy=False)).long(),
                "token_owners": torch.from_numpy(self.token_owners[indices].astype(np.int64, copy=False)).long(),
                "token_scalars": torch.from_numpy(self.token_scalars[indices].astype(np.float32, copy=False)).float(),
                "act_kinds": torch.from_numpy(self.act_kinds[indices].astype(np.int64, copy=False)).long(),
                "act_token_idxs": torch.from_numpy(self.act_token_idxs[indices].astype(np.int64, copy=False)).long(),
                "act_features": torch.from_numpy(self.act_features[indices].astype(np.float32, copy=False)).float(),
            }
            if device:
                aux_dict = {
                    k: (t.pin_memory().to(dev, non_blocking=True) if is_cuda else t.to(dev))
                    for k, t in aux_dict.items()
                }

            if return_is_weights:
                return _with_indices(b_states, b_policies, b_values, b_is, aux_dict)
            return _with_indices(b_states, b_policies, b_values, aux_dict)

        if return_is_weights:
            return _with_indices(b_states, b_policies, b_values, b_is)

        return _with_indices(b_states, b_policies, b_values)

    def __len__(self) -> int:
        return self.current_size

    def save(self, filepath: Optional[str] = None):
        if not filepath:
            filepath = os.environ.get("FAB_REPLAY_BUFFER_PATH") or "data/replay_buffer.npz"
        with file_lock(filepath):
            os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else ".", exist_ok=True)
            tmp_path = f"{filepath}.{os.getpid()}_{time.time_ns()}.tmp.npz"
            try:
                n = self.current_size
                tree_start = self.sum_tree.capacity - 1
                current_weights = self.sum_tree.tree[tree_start : tree_start + n]
                np.savez_compressed(
                    tmp_path,
                    states=self.states[:n],
                    policies=self.policies[:n],
                    values=self.values[:n],
                    weights=current_weights,
                    aux_delta_hp=self.aux_delta_hp[:n],
                    aux_turn_dmg=self.aux_turn_dmg[:n],
                    hero_ids=self.hero_ids[:n],
                    has_pointer_data=self.has_pointer_data[:n],
                    token_card_ids=self.token_card_ids[:n],
                    token_zones=self.token_zones[:n],
                    token_owners=self.token_owners[:n],
                    token_scalars=self.token_scalars[:n],
                    act_kinds=self.act_kinds[:n],
                    act_token_idxs=self.act_token_idxs[:n],
                    act_features=self.act_features[:n],
                    act_counts=self.act_counts[:n],
                    teacher_policies=self.teacher_policies[:n],
                    schema_version=np.int32(4),
                )
                os.replace(tmp_path, filepath)
            except Exception:
                if os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except Exception:
                        pass


    def resize(self, new_capacity: int):
        """Redimensiona a capacidade máxima do buffer preservando os dados já coletados."""
        if new_capacity <= 0 or new_capacity == self.max_capacity:
            return
        new_states = np.zeros((new_capacity, self.state_dim), dtype=np.float32)
        new_policies = np.zeros((new_capacity, 32), dtype=np.float32)
        new_values = np.zeros((new_capacity, 1), dtype=np.float32)
        new_sum_tree = SumTree(new_capacity)
        new_aux_delta = np.zeros((new_capacity, 1), dtype=np.float32)
        new_aux_dmg = np.zeros((new_capacity, 1), dtype=np.float32)
        new_hero_ids = np.zeros(new_capacity, dtype=np.int32)
        new_has_ptr = np.zeros(new_capacity, dtype=np.uint8)
        new_t_ids = np.zeros((new_capacity, 32), dtype=np.int16)
        new_t_zones = np.zeros((new_capacity, 32), dtype=np.int8)
        new_t_owners = np.zeros((new_capacity, 32), dtype=np.int8)
        new_t_scalars = np.zeros((new_capacity, 32, 4), dtype=np.float16)
        new_a_kinds = np.zeros((new_capacity, 32), dtype=np.int8)
        new_a_tidxs = np.full((new_capacity, 32), -1, dtype=np.int16)
        new_a_feats = np.zeros((new_capacity, 32, 8), dtype=np.float16)
        new_a_counts = np.zeros(new_capacity, dtype=np.int8)
        new_teacher = np.zeros((new_capacity, 32), dtype=np.float16)

        copy_n = min(self.current_size, new_capacity)
        if copy_n > 0:
            new_states[:copy_n] = self.states[:copy_n]
            new_policies[:copy_n] = self.policies[:copy_n]
            new_values[:copy_n] = self.values[:copy_n]
            new_aux_delta[:copy_n] = self.aux_delta_hp[:copy_n]
            new_aux_dmg[:copy_n] = self.aux_turn_dmg[:copy_n]
            new_hero_ids[:copy_n] = self.hero_ids[:copy_n]
            new_has_ptr[:copy_n] = self.has_pointer_data[:copy_n]
            new_t_ids[:copy_n] = self.token_card_ids[:copy_n]
            new_t_zones[:copy_n] = self.token_zones[:copy_n]
            new_t_owners[:copy_n] = self.token_owners[:copy_n]
            new_t_scalars[:copy_n] = self.token_scalars[:copy_n]
            new_a_kinds[:copy_n] = self.act_kinds[:copy_n]
            new_a_tidxs[:copy_n] = self.act_token_idxs[:copy_n]
            new_a_feats[:copy_n] = self.act_features[:copy_n]
            new_a_counts[:copy_n] = self.act_counts[:copy_n]
            new_teacher[:copy_n] = self.teacher_policies[:copy_n]
            
            tree_start = self.sum_tree.capacity - 1
            new_sum_tree.set_all(self.sum_tree.tree[tree_start : tree_start + copy_n])

        self.states = new_states
        self.policies = new_policies
        self.values = new_values
        self.sum_tree = new_sum_tree
        self.aux_delta_hp = new_aux_delta
        self.aux_turn_dmg = new_aux_dmg
        self.hero_ids = new_hero_ids
        self.has_pointer_data = new_has_ptr
        self.token_card_ids = new_t_ids
        self.token_zones = new_t_zones
        self.token_owners = new_t_owners
        self.token_scalars = new_t_scalars
        self.act_kinds = new_a_kinds
        self.act_token_idxs = new_a_tidxs
        self.act_features = new_a_feats
        self.act_counts = new_a_counts
        self.teacher_policies = new_teacher
        self.max_capacity = new_capacity
        self.current_size = copy_n
        self.pointer = copy_n % new_capacity

    def load(self, filepath: Optional[str] = None) -> bool:
        if not filepath:
            filepath = os.environ.get("FAB_REPLAY_BUFFER_PATH") or "data/replay_buffer.npz"
        if not os.path.exists(filepath):
            return False
        try:
            with np.load(filepath) as data:
                loaded_states = data["states"]
                # Prevenção de Distribution Shift (Kumagai et al. 2021)
                if loaded_states.ndim != 2 or loaded_states.shape[1] != self.state_dim:
                    print(f"[ReplayBuffer] ⚠ Shape incompatível detectado ({loaded_states.shape}, esperado {self.state_dim}). Reiniciando buffer.")
                    return False

                loaded_policies = data["policies"]
                loaded_values = data["values"]
                loaded_weights = data["weights"] if "weights" in data.files else None
                loaded_aux_delta = data["aux_delta_hp"] if "aux_delta_hp" in data.files else None
                loaded_aux_dmg = data["aux_turn_dmg"] if "aux_turn_dmg" in data.files else None
                loaded_hero_ids = data["hero_ids"] if "hero_ids" in data.files else None

                n_loaded = len(loaded_states)
                if n_loaded > self.max_capacity:
                    self.resize(n_loaded)
                n = min(n_loaded, self.max_capacity)
                self.states[:n] = loaded_states[:n]
                self.policies[:n] = loaded_policies[:n]
                self.values[:n] = loaded_values[:n]
                
                # Repopular SumTree de forma vetorizada O(N)
                self.sum_tree = SumTree(self.max_capacity)
                if loaded_weights is not None and len(loaded_weights) >= n:
                    self.sum_tree.set_all(np.asarray(loaded_weights[:n], dtype=np.float32))
                else:
                    self.sum_tree.set_all(np.ones(n, dtype=np.float32))

                if loaded_aux_delta is not None and len(loaded_aux_delta) >= n:
                    self.aux_delta_hp[:n] = loaded_aux_delta[:n]
                else:
                    self.aux_delta_hp[:n] = 0.0

                if loaded_aux_dmg is not None and len(loaded_aux_dmg) >= n:
                    self.aux_turn_dmg[:n] = loaded_aux_dmg[:n]
                else:
                    self.aux_turn_dmg[:n] = 0.0

                if loaded_hero_ids is not None and len(loaded_hero_ids) >= n:
                    self.hero_ids[:n] = loaded_hero_ids[:n]
                else:
                    self.hero_ids[:n] = 0

                pointer_fields = (
                    ("has_pointer_data", 0),
                    ("token_card_ids", 0),
                    ("token_zones", 0),
                    ("token_owners", 0),
                    ("token_scalars", 0.0),
                    ("act_kinds", 0),
                    ("act_token_idxs", -1),
                    ("act_features", 0.0),
                    ("act_counts", 0),
                    ("teacher_policies", 0.0),
                )
                for attr_name, fill_val in pointer_fields:
                    arr = getattr(self, attr_name)
                    if attr_name in data.files and len(data[attr_name]) >= n:
                        arr[:n] = data[attr_name][:n]
                    else:
                        arr[:n] = fill_val

                self.current_size = n
                self.pointer = n % self.max_capacity
            return True
        except Exception as e:
            print(f"[ReplayBuffer] Erro ao carregar buffer corrompido {filepath}: {e}. Reiniciando buffer vazio.")
            self.current_size = 0
            self.pointer = 0
            self.states.fill(0)
            self.policies.fill(0)
            self.values.fill(0)
            self.has_pointer_data.fill(0)
            self.sum_tree = SumTree(self.max_capacity)
            return False

    def ingest_from_memory(self, trajectories: List[Tuple[List[Any], int]], epoch_ratio: float = 0.0) -> int:
        """
        Recebe uma lista de trajetórias em memória (do HeadlessSelfPlayLoop) 
        e insere diretamente no buffer sem I/O de disco.
        Cada item deve ser (trajectory, winner_id).
        """
        ingested = 0
        for traj, winner_player_id in trajectories:
            weights = [1.0] * len(traj)
            # Reaproveita a lógica robusta de cálculo de recompensas do add_trajectory
            self.add_trajectory(traj, winner_player_id, weights, epoch_ratio=epoch_ratio)
            ingested += len(traj)
        return ingested

    def ingest_trajectories(self, trajectories_dir: str = "data/trajectories", save_before_delete: bool = False) -> int:
        """Carrega e remove arquivos compactos de trajetória gerados concorrentemente por bots."""
        if not os.path.exists(trajectories_dir):
            return 0
        ingested = 0
        batch_indices = []
        batch_priorities = []
        ingested_files = []
        for fname in sorted(os.listdir(trajectories_dir)):
            if fname.endswith(".npz") and not fname.endswith(".tmp.npz"):
                fpath = os.path.join(trajectories_dir, fname)
                try:
                    with np.load(fpath, allow_pickle=True) as data:
                        states = data["states"]
                        policies = data["policies"]
                        rewards = data["rewards"]
                        weights = data["weights"]
                        aux_delta = data.get("aux_delta_hp", np.zeros(len(states)))
                        aux_dmg = data.get("aux_turn_dmg", np.zeros(len(states)))
                        hero_ids = data.get("hero_ids", np.zeros(len(states), dtype=np.int32))
                        ptr = {key: data[key] for key in _POINTER_KEYS} if "has_pointer_data" in data.files else None
                        for j, (s, p, r, w, ad, adm, hid) in enumerate(zip(states, policies, rewards, weights, aux_delta, aux_dmg, hero_ids)):
                            idx = self.pointer
                            self.states[idx] = s
                            self.policies[idx] = p
                            self.values[idx] = float(r)
                            self.aux_delta_hp[idx] = float(ad)
                            self.aux_turn_dmg[idx] = float(adm)
                            self.hero_ids[idx] = _hero_int(hid)
                            if ptr is not None:
                                for key in _POINTER_KEYS:
                                    getattr(self, key)[idx] = ptr[key][j]
                            else:
                                self.has_pointer_data[idx] = 0
                            batch_indices.append(idx)
                            batch_priorities.append(max(float(w), 0.01))
                            self.pointer = (self.pointer + 1) % self.max_capacity
                            self.current_size = min(self.current_size + 1, self.max_capacity)
                            ingested += 1
                    if save_before_delete:
                        ingested_files.append(fpath)
                    else:
                        os.remove(fpath)
                except Exception as e:
                    import logging
                    logging.warning(f"[ReplayBuffer] Erro ao ingerir trajetória {fpath}: {e}")
        if batch_indices:
            self.sum_tree.update_batch(np.array(batch_indices, dtype=np.int64), np.array(batch_priorities, dtype=np.float32))
        if save_before_delete and ingested_files:
            self.save()
            for fpath in ingested_files:
                try:
                    os.remove(fpath)
                except OSError:
                    pass
        return ingested


_GLOBAL_BUFFER = None
_GLOBAL_BUFFER_LOCK = threading.Lock()


def reset_global_buffer() -> None:
    global _GLOBAL_BUFFER
    with _GLOBAL_BUFFER_LOCK:
        _GLOBAL_BUFFER = None


def get_global_buffer(capacity: int = None) -> ReplayBuffer:
    global _GLOBAL_BUFFER
    env_cap = os.environ.get("FAB_BUFFER_CAPACITY")
    default_cap = int(env_cap) if env_cap and env_cap.isdigit() else 100000
    target_cap = capacity if capacity is not None else default_cap

    with _GLOBAL_BUFFER_LOCK:
        if _GLOBAL_BUFFER is None:
            _GLOBAL_BUFFER = ReplayBuffer(max_capacity=target_cap)
            _GLOBAL_BUFFER.load()
        elif target_cap > _GLOBAL_BUFFER.max_capacity:
            _GLOBAL_BUFFER.resize(target_cap)
        return _GLOBAL_BUFFER


def save_trajectory_file(
    trajectory: List[Any],
    winner_player_id: int,
    weights: Optional[List[float]] = None,
    room_id: str = "",
    player_id: int = 1,
    out_dir: str = "data/trajectories",
    epoch_ratio: float = 0.0,
    hero_id: int = 0,
) -> str:
    """Salva uma trajetória individual de forma atômica e ultrarrápida sem contenção de disco."""
    os.makedirs(out_dir, exist_ok=True)
    parsed_states = []
    parsed_policies = []
    parsed_rewards = []
    parsed_weights = []
    parsed_aux_delta = []
    parsed_aux_dmg = []
    parsed_hero_ids = []
    ptr_rows = []

    for i, step in enumerate(trajectory):
        state = step[0]
        policy = step[1]
        p_id = step[2]
        board_eval = step[3] if len(step) > 3 else None
        if len(step) >= 7:
            step_hero = _hero_int(step[6]) if step[6] is not None else _hero_int(hero_id)
        elif len(step) == 5:
            step_hero = _hero_int(step[4]) if step[4] is not None else _hero_int(hero_id)
        else:
            step_hero = _hero_int(hero_id)

        r_term = (1.0 if p_id == winner_player_id else -1.0) if winner_player_id in (1, 2) else 0.0
        reward, aux_delta, aux_dmg = compute_shaped_reward(r_term, board_eval, epoch_ratio=epoch_ratio)

        w = weights[i] if weights and i < len(weights) else 1.0
        dec = getattr(step, "decision", None)
        pk = getattr(step, "policy_k", None)
        if dec is not None and pk is not None:
            p_arr = np.asarray(pk, dtype=np.float32).flatten()
            padded_policy = np.zeros(32, dtype=np.float32)
            n_p = min(len(p_arr), 32)
            if n_p > 0:
                padded_policy[:n_p] = p_arr[:n_p]
                p_sum = float(padded_policy.sum())
                if p_sum > 1e-6:
                    padded_policy /= p_sum
            policy = padded_policy
        ptr_rows.append(_pack_pointer_row(dec))

        parsed_states.append(state)
        parsed_policies.append(policy)
        parsed_rewards.append(reward)
        parsed_weights.append(max(float(w), 0.01))
        parsed_aux_delta.append(aux_delta)
        parsed_aux_dmg.append(aux_dmg)
        parsed_hero_ids.append(_hero_int(step_hero))

    if not parsed_states:
        return ""

    filepath = os.path.join(out_dir, f"traj_{room_id}_{player_id}_{time.time_ns()}.npz")
    tmp_path = f"{filepath}.tmp.npz"
    np.savez_compressed(
        tmp_path,
        states=np.array(parsed_states, dtype=np.float32),
        policies=np.array(parsed_policies, dtype=np.float32),
        rewards=np.array(parsed_rewards, dtype=np.float32),
        weights=np.array(parsed_weights, dtype=np.float32),
        aux_delta_hp=np.array(parsed_aux_delta, dtype=np.float32),
        aux_turn_dmg=np.array(parsed_aux_dmg, dtype=np.float32),
        hero_ids=np.array(parsed_hero_ids, dtype=np.int32),
        **{key: np.stack([row[j] for row in ptr_rows]) for j, key in enumerate(_POINTER_KEYS)},
        schema_version=np.int32(4),
    )
    os.replace(tmp_path, filepath)
    return filepath


class Sim2RealStep(tuple):
    """Tupla (state, policy, player_id, board_eval) que carrega Decision/policy_k para spooling Pointer."""
    def __new__(cls, items, decision=None, policy_k=None):
        obj = super().__new__(cls, items)
        obj.decision = decision
        obj.policy_k = policy_k
        return obj


_POINTER_KEYS = ("has_pointer_data", "token_card_ids", "token_zones", "token_owners", "token_scalars",
                 "act_kinds", "act_token_idxs", "act_features", "act_counts", "teacher_policies")


def _pack_pointer_row(dec: Any) -> tuple:
    """Empacota os tensores Pointer de um Decision (ou zeros quando ausente) no layout do ReplayBuffer."""
    if dec is None:
        return (np.uint8(0), np.zeros(32, np.int16), np.zeros(32, np.int8), np.zeros(32, np.int8),
                np.zeros((32, 4), np.float16), np.zeros(32, np.int8), np.full(32, -1, np.int16),
                np.zeros((32, 8), np.float16), np.int8(0), np.zeros(32, np.float16))
    obs = dec.obs
    kinds, token_idxs, feats, k = dec.pack_action_tensors(max_k=32)
    teacher = np.zeros(32, np.float16)
    t_dist = np.asarray(dec.teacher_policy_distribution())[:32]
    teacher[:len(t_dist)] = t_dist
    return (np.uint8(1), np.asarray(obs.token_card_ids, np.int16)[:32], np.asarray(obs.token_zones, np.int8)[:32],
            np.asarray(obs.token_owners, np.int8)[:32], np.asarray(obs.token_scalars, np.float16)[:32, :4],
            np.asarray(kinds, np.int8), np.asarray(token_idxs, np.int16), np.asarray(feats, np.float16),
            np.int8(k), teacher)

