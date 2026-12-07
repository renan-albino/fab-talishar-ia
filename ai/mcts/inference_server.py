"""
ai/mcts/inference_server.py
===========================
Arquitetura Actor-Evaluator (Centralized Batch Inference) para ISMCTS.

Permite escalabilidade multicore real para a simulação do ISMCTS,
contornando o Global Interpreter Lock (GIL) do Python sem exaurir a VRAM
ou causar problemas de contexto CUDA entre subprocessos.

Componentes:
  1. RemoteModelProxy: Interface injetada nos workers (Actors) que simula
     o modelo PyTorch, enviando requisições de inferência via multiprocessing.Pipe
     e recebendo priors, values e saídas auxiliares.
  2. BatchedInferenceServer: Executado no processo principal (Evaluator).
     Ouve múltiplos pipes usando multiprocessing.connection.wait, agrupa tensores
     em batches dinâmicos [N, 832], executa forward pass único na GPU/CPU
     e fatia as respostas de volta para cada worker correspondente.
"""

import time
import numpy as np
import torch
import torch.nn.functional as F
from multiprocessing import connection
from typing import List, Tuple, Dict, Any, Optional, Union

from ai.logger import get_logger

logger = get_logger("mcts.inference_server")

STATE_DIM = 832
ACTION_DIM = 32


class RemoteModelProxy:
    """
    Interface que simula o modelo FaBPolicyValueNetwork nos workers de MCTS (Actors).

    Envia requisições de inferência via multiprocessing.Pipe em lote e aguarda
    a resposta (policy_logits, values, aux_dict).
    Totalmente desacoplado de CUDA/GPU — opera estritamente com tensores CPU / NumPy.
    """

    def __init__(self, conn: connection.Connection):
        self.conn = conn

    def eval(self) -> "RemoteModelProxy":
        """No-op para compatibilidade com código que chama model.eval()."""
        return self

    def train(self, mode: bool = True) -> "RemoteModelProxy":
        """No-op para compatibilidade."""
        return self

    def to(self, device: Any) -> "RemoteModelProxy":
        """No-op para compatibilidade com código que chama model.to(device)."""
        return self

    def parameters(self):
        """Retorna gerador vazio para compatibilidade."""
        return iter([])

    def __call__(
        self,
        x: Union[torch.Tensor, np.ndarray],
        return_aux: bool = False,
    ) -> Union[Tuple[torch.Tensor, torch.Tensor], Tuple[torch.Tensor, torch.Tensor, Dict[str, torch.Tensor]]]:
        """
        Executa inferência enviando tensores pelo Pipe IPC e aguardando resposta.
        Retorna torch.Tensor em CPU para compatibilidade transparente com downstream.
        """
        if isinstance(x, torch.Tensor):
            x_np = x.detach().cpu().numpy()
        else:
            x_np = np.asarray(x, dtype=np.float32)

        if x_np.ndim == 1:
            x_np = x_np[np.newaxis, :]

        if x_np.shape[0] == 0:
            empty_policy = torch.zeros((0, ACTION_DIM), dtype=torch.float32)
            empty_val = torch.zeros((0, 1), dtype=torch.float32)
            if return_aux:
                return empty_policy, empty_val, {}
            return empty_policy, empty_val

        self.conn.send(("infer", x_np, bool(return_aux)))
        policy_np, values_np, aux_dict = self.conn.recv()

        policy_tensor = torch.from_numpy(policy_np)
        values_tensor = torch.from_numpy(values_np)

        if return_aux:
            aux_tensors = {k: torch.from_numpy(v) for k, v in aux_dict.items()}
            return policy_tensor, values_tensor, aux_tensors
        return policy_tensor, values_tensor

    def predict_state(
        self,
        state_vector: Union[torch.Tensor, np.ndarray],
        device: str = "cpu",
    ) -> Tuple[np.ndarray, float]:
        """
        Avalia um estado único e retorna probabilidades (softmax) e value escalar.
        Compatível com a API de FaBPolicyValueNetwork.predict_state.
        """
        if isinstance(state_vector, torch.Tensor):
            s_np = state_vector.detach().cpu().numpy()
        else:
            s_np = np.asarray(state_vector, dtype=np.float32)

        if s_np.size == 0:
            return np.ones(ACTION_DIM, dtype=np.float32) / float(ACTION_DIM), 0.0

        if s_np.ndim == 1:
            s_np = s_np[np.newaxis, :]

        self.conn.send(("infer", s_np, False))
        policy_np, values_np, _ = self.conn.recv()

        # Softmax nos logits para retornar distribuição de probabilidade
        logits = policy_np[0]
        exp_logits = np.exp(logits - np.max(logits))
        probs = (exp_logits / np.sum(exp_logits)).astype(np.float32)
        value = float(values_np.flat[0]) if values_np.size > 0 else 0.0
        return probs, value

    def predict_states(
        self,
        state_vectors: Union[List[np.ndarray], np.ndarray],
        device: Optional[str] = None,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Avalia múltiplos vetores de estado simultaneamente em batch.
        Retorna (probs, values) com probs [N, 32] e values [N, 1].
        """
        if isinstance(state_vectors, list):
            if not state_vectors:
                return np.zeros((0, ACTION_DIM), dtype=np.float32), np.zeros((0, 1), dtype=np.float32)
            batch_arr = np.stack(state_vectors, axis=0).astype(np.float32)
        else:
            batch_arr = np.asarray(state_vectors, dtype=np.float32)

        if batch_arr.size == 0:
            return np.zeros((0, ACTION_DIM), dtype=np.float32), np.zeros((0, 1), dtype=np.float32)

        if batch_arr.ndim == 1:
            batch_arr = batch_arr[np.newaxis, :]

        self.conn.send(("infer", batch_arr, False))
        policy_np, values_np, _ = self.conn.recv()

        if values_np.ndim == 1:
            values_np = values_np[:, np.newaxis]

        exp_logits = np.exp(policy_np - np.max(policy_np, axis=-1, keepdims=True))
        probs = (exp_logits / np.sum(exp_logits, axis=-1, keepdims=True)).astype(np.float32)
        return probs, values_np

    def evaluate_decision(
        self,
        decision: Any,
        device: Optional[str] = None,
    ) -> Tuple[np.ndarray, float]:
        """Avalia Decision via Pipe IPC ('infer_ptr') e retorna (probs_k, value)."""
        if not getattr(decision, "legal_actions", ()):
            return np.zeros(0, dtype=np.float32), 0.0
        kinds, token_idxs, feats, k = decision.pack_action_tensors(max_k=32)
        if k <= 0:
            return np.zeros(0, dtype=np.float32), 0.0
        obs = decision.obs
        payload = (
            np.asarray(obs.token_card_ids),
            np.asarray(obs.token_zones),
            np.asarray(obs.token_owners),
            np.asarray(obs.token_scalars, dtype=np.float32),
            np.asarray(obs.global_vec, dtype=np.float32),
            kinds[:k],
            token_idxs[:k],
            feats[:k],
            k,
        )
        self.conn.send(("infer_ptr", payload))
        probs_k, val = self.conn.recv()
        return np.asarray(probs_k, dtype=np.float32), float(val)

    def predict_observation_values(
        self,
        states: List[Any],
        device: Optional[str] = None,
    ) -> List[float]:
        """Avalia estados brutos via Pipe IPC ('infer_obs_val') e retorna lista de values."""
        if not states:
            return []
        from ai.env.decision import build_observation
        obs_list = [build_observation(st) for st in states]
        payload = (
            np.stack([np.asarray(o.token_card_ids) for o in obs_list], axis=0),
            np.stack([np.asarray(o.token_zones) for o in obs_list], axis=0),
            np.stack([np.asarray(o.token_owners) for o in obs_list], axis=0),
            np.stack([np.asarray(o.token_scalars, dtype=np.float32) for o in obs_list], axis=0),
            np.stack([np.asarray(o.global_vec, dtype=np.float32) for o in obs_list], axis=0),
        )
        self.conn.send(("infer_obs_val", payload))
        return list(self.conn.recv())

    def predict_value_with_uncertainty(
        self,
        state_vector: Union[torch.Tensor, np.ndarray],
        num_samples: int = 8,
        device: Optional[str] = None,
    ) -> Tuple[float, float]:
        """Estima (mean_value, sigma) via Pipe IPC ('infer_unc')."""
        s_np = state_vector.detach().cpu().numpy() if isinstance(state_vector, torch.Tensor) else np.asarray(state_vector, dtype=np.float32)
        self.conn.send(("infer_unc", (s_np, int(num_samples))))
        mean_v, sigma = self.conn.recv()
        return float(mean_v), float(sigma)


class BatchedInferenceServer:
    """
    Servidor de Inferência em Lote executado no processo principal (Evaluator).

    Escuta conexões de múltiplos workers via multiprocessing.connection.wait,
    agrupa requisições concorrentes em batches dinâmicos [N, 832], executa
    o forward pass no modelo real (com acesso à GPU/CUDA) e distribui as fatias
    de volta aos workers correspondentes.
    """

    def __init__(
        self,
        model: Optional[Any] = None,
        device: Union[str, torch.device] = "cpu",
        batch_timeout_ms: float = 2.0,
        use_amp: bool = True,
    ):
        self.model = model
        self.device = torch.device(device) if isinstance(device, str) else device
        self.batch_timeout_s = max(0.0005, batch_timeout_ms / 1000.0)
        self.use_amp = use_amp and (self.device.type == "cuda")

    def serve(
        self,
        pipes: List[connection.Connection],
        timeout: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """
        Loop principal de serviço.
        Ouve os pipes até que todos os workers enviem a mensagem 'done' ou desconectem.

        Returns:
            Lista de payloads retornados pelos workers com a tag 'done' (Resumos de Nível 1).
        """
        active_conns = list(pipes)
        results: List[Dict[str, Any]] = []
        start_time = time.time()

        def _classify(conn, msg, flat_reqs, ptr_reqs, obs_reqs, unc_reqs, done_list):
            if not isinstance(msg, tuple) or len(msg) < 2:
                logger.warning(f"Mensagem inesperada no pipe: {type(msg)}")
                return
            tag, payload = msg[0], msg[1]
            if tag == "infer":
                ret_aux = bool(msg[2]) if len(msg) >= 3 else False
                flat_reqs.append((conn, payload, ret_aux))
            elif tag == "infer_ptr":
                ptr_reqs.append((conn, payload))
            elif tag == "infer_obs_val":
                obs_reqs.append((conn, payload))
            elif tag == "infer_unc":
                unc_reqs.append((conn, payload))
            elif tag == "done":
                results.append(payload)
                done_list.append(conn)
            else:
                logger.warning(f"Tag desconhecida recebida: {tag}")

        while active_conns:
            elapsed = time.time() - start_time
            if timeout is not None and elapsed >= timeout:
                logger.error(f"Timeout de {timeout}s atingido no BatchedInferenceServer.")
                break

            remaining = timeout - elapsed if timeout is not None else 0.05
            poll_timeout = min(0.05, max(0.0, remaining))
            ready = connection.wait(active_conns, timeout=poll_timeout)
            if not ready:
                continue

            flat_requests: List[Tuple[connection.Connection, np.ndarray, bool]] = []
            ptr_requests: List[Tuple[connection.Connection, Tuple]] = []
            obs_requests: List[Tuple[connection.Connection, Tuple]] = []
            unc_requests: List[Tuple[connection.Connection, Tuple]] = []
            done_conns: List[connection.Connection] = []

            for conn in ready:
                try:
                    msg = conn.recv()
                except (EOFError, BrokenPipeError, ConnectionResetError):
                    done_conns.append(conn)
                    continue
                except Exception as e:
                    logger.warning(f"Erro ao ler mensagem do pipe: {e}")
                    done_conns.append(conn)
                    continue
                _classify(conn, msg, flat_requests, ptr_requests, obs_requests, unc_requests, done_conns)

            for conn in done_conns:
                if conn in active_conns:
                    active_conns.remove(conn)

            # Agrupamento dinâmico dentro da janela batch_timeout_s
            busy_conns = {r[0] for r in flat_requests} | {r[0] for r in ptr_requests} | {r[0] for r in obs_requests} | {r[0] for r in unc_requests}
            if busy_conns and len(busy_conns) < len(active_conns):
                remaining_conns = [c for c in active_conns if c not in busy_conns]
                if remaining_conns:
                    more_ready = connection.wait(remaining_conns, timeout=self.batch_timeout_s)
                    more_done: List[connection.Connection] = []
                    for conn in more_ready:
                        try:
                            msg = conn.recv()
                            _classify(conn, msg, flat_requests, ptr_requests, obs_requests, unc_requests, more_done)
                        except Exception:
                            more_done.append(conn)
                    for conn in more_done:
                        if conn in active_conns:
                            active_conns.remove(conn)

            if flat_requests:
                self._process_batch(flat_requests)
            if ptr_requests:
                self._process_ptr_batch(ptr_requests)
            if obs_requests:
                self._process_obs_val_batch(obs_requests)
            if unc_requests:
                self._process_unc_requests(unc_requests)

        return results

    def _process_batch(self, batch_requests: List[Tuple[connection.Connection, np.ndarray, bool]]) -> None:
        """Executa um forward pass batched para todas as requisições acumuladas e fatia as respostas."""
        sizes = [req[1].shape[0] for req in batch_requests]
        combined_np = np.concatenate([req[1] for req in batch_requests], axis=0)
        total_n = combined_np.shape[0]
        need_aux = any(req[2] for req in batch_requests)

        if self.model is not None:
            try:
                if hasattr(self.model, "eval"):
                    self.model.eval()
                with torch.inference_mode():
                    x_tensor = torch.from_numpy(combined_np).float().to(self.device)
                    if self.use_amp:
                        with torch.amp.autocast(device_type="cuda", dtype=torch.float16):
                            if need_aux:
                                try:
                                    out = self.model(x_tensor, return_aux=True)
                                except TypeError:
                                    out = self.model(x_tensor)
                            else:
                                out = self.model(x_tensor)
                    else:
                        if need_aux:
                            try:
                                out = self.model(x_tensor, return_aux=True)
                            except TypeError:
                                out = self.model(x_tensor)
                        else:
                            out = self.model(x_tensor)

                    if isinstance(out, (tuple, list)) and len(out) == 3:
                        logits_t, val_t, aux_t = out
                        logits_np = logits_t.float().detach().cpu().numpy()
                        val_np = val_t.float().detach().cpu().numpy()
                        aux_np = (
                            {k: v.float().detach().cpu().numpy() for k, v in aux_t.items()}
                            if (need_aux and isinstance(aux_t, dict))
                            else {}
                        )
                    elif isinstance(out, (tuple, list)) and len(out) == 2:
                        logits_t, val_t = out
                        logits_np = logits_t.float().detach().cpu().numpy()
                        val_np = val_t.float().detach().cpu().numpy()
                        aux_np = {}
                    else:
                        logits_np = out.float().detach().cpu().numpy()
                        val_np = np.zeros((total_n, 1), dtype=np.float32)
                        aux_np = {}
            except Exception as e:
                logger.error(f"Erro na execução da rede neural no BatchedInferenceServer: {e}", exc_info=True)
                logits_np = np.zeros((total_n, ACTION_DIM), dtype=np.float32)
                val_np = np.zeros((total_n, 1), dtype=np.float32)
                aux_np = {}
        else:
            logits_np = np.zeros((total_n, ACTION_DIM), dtype=np.float32)
            val_np = np.zeros((total_n, 1), dtype=np.float32)
            aux_np = {}

        if val_np.ndim == 1:
            val_np = val_np[:, np.newaxis]
        elif val_np.ndim == 0:
            val_np = np.full((total_n, 1), float(val_np), dtype=np.float32)

        if logits_np.ndim == 1:
            logits_np = logits_np[np.newaxis, :]

        # Fatiamento e envio direto a cada worker
        offset = 0
        for (conn, _, _), size in zip(batch_requests, sizes):
            w_policy = logits_np[offset : offset + size]
            w_val = val_np[offset : offset + size]
            w_aux = {k: v[offset : offset + size] for k, v in aux_np.items()}
            try:
                conn.send((w_policy, w_val, w_aux))
            except Exception as e:
                logger.warning(f"Erro ao despachar resposta para worker: {e}")
            offset += size

    def _process_ptr_batch(self, ptr_requests: List[Tuple[connection.Connection, Tuple]]) -> None:
        """Executa forward_pointer batched para requisições 'infer_ptr' e retorna (probs_k, val)."""
        bsz = len(ptr_requests)
        ks = [int(req[1][8]) for req in ptr_requests]
        max_k = max(1, max(ks))

        if self.model is None or not hasattr(self.model, "forward_pointer"):
            for (conn, _), k_i in zip(ptr_requests, ks):
                try:
                    conn.send((np.ones(k_i, dtype=np.float32) / float(max(1, k_i)), 0.0))
                except Exception as e:
                    logger.warning(f"Erro ao despachar resposta ptr fallback: {e}")
            return

        try:
            card_ids = np.stack([req[1][0] for req in ptr_requests], axis=0)
            zones = np.stack([req[1][1] for req in ptr_requests], axis=0)
            owners = np.stack([req[1][2] for req in ptr_requests], axis=0)
            scalars = np.stack([req[1][3] for req in ptr_requests], axis=0)
            globals_np = np.stack([req[1][4] for req in ptr_requests], axis=0)

            act_kinds = np.zeros((bsz, max_k), dtype=np.int64)
            act_tidxs = np.full((bsz, max_k), -1, dtype=np.int64)
            feat_dim = ptr_requests[0][1][7].shape[-1]
            act_feats = np.zeros((bsz, max_k, feat_dim), dtype=np.float32)
            for i, req in enumerate(ptr_requests):
                k_i = ks[i]
                act_kinds[i, :k_i] = req[1][5]
                act_tidxs[i, :k_i] = req[1][6]
                act_feats[i, :k_i] = req[1][7]

            if hasattr(self.model, "eval"):
                self.model.eval()
            with torch.inference_mode():
                t_cids = torch.from_numpy(card_ids).to(self.device)
                t_zones = torch.from_numpy(zones).to(self.device)
                t_owners = torch.from_numpy(owners).to(self.device)
                t_scalars = torch.from_numpy(scalars).to(self.device)
                t_glob = torch.from_numpy(globals_np).to(self.device)
                t_kinds = torch.from_numpy(act_kinds).to(self.device)
                t_tidxs = torch.from_numpy(act_tidxs).to(self.device)
                t_feats = torch.from_numpy(act_feats).to(self.device)
                t_counts = torch.tensor(ks, dtype=torch.long, device=self.device)

                if self.use_amp:
                    with torch.amp.autocast(device_type="cuda", dtype=torch.float16):
                        logits_t, val_t = self.model.forward_pointer(
                            t_cids, t_zones, t_owners, t_scalars, t_glob,
                            t_kinds, t_tidxs, t_feats, act_counts=t_counts,
                        )
                else:
                    logits_t, val_t = self.model.forward_pointer(
                        t_cids, t_zones, t_owners, t_scalars, t_glob,
                        t_kinds, t_tidxs, t_feats, act_counts=t_counts,
                    )
                logits_np = logits_t.float().detach().cpu().numpy()
                val_np = val_t.float().detach().cpu().numpy()
        except Exception as e:
            logger.error(f"Erro em _process_ptr_batch: {e}", exc_info=True)
            logits_np = np.zeros((bsz, max_k), dtype=np.float32)
            val_np = np.zeros((bsz, 1), dtype=np.float32)

        for i, (conn, _) in enumerate(ptr_requests):
            k_i = ks[i]
            row = logits_np[i, :k_i]
            exp_l = np.exp(row - np.max(row))
            probs_k = (exp_l / max(1e-9, float(np.sum(exp_l)))).astype(np.float32)
            val_i = float(val_np[i].flat[0]) if val_np.size > i else 0.0
            try:
                conn.send((probs_k, val_i))
            except Exception as e:
                logger.warning(f"Erro ao despachar resposta ptr: {e}")

    def _process_obs_val_batch(self, obs_requests: List[Tuple[connection.Connection, Tuple]]) -> None:
        """Executa encode_observation_tokens -> value_head batched para 'infer_obs_val'."""
        sizes = [int(req[1][0].shape[0]) for req in obs_requests]
        total_n = sum(sizes)

        if self.model is None or not hasattr(self.model, "encode_observation_tokens"):
            vals_np = np.zeros(total_n, dtype=np.float32)
        else:
            try:
                card_ids = np.concatenate([req[1][0] for req in obs_requests], axis=0)
                zones = np.concatenate([req[1][1] for req in obs_requests], axis=0)
                owners = np.concatenate([req[1][2] for req in obs_requests], axis=0)
                scalars = np.concatenate([req[1][3] for req in obs_requests], axis=0)
                globals_np = np.concatenate([req[1][4] for req in obs_requests], axis=0)

                if hasattr(self.model, "eval"):
                    self.model.eval()
                with torch.inference_mode():
                    t_cids = torch.from_numpy(card_ids).to(self.device)
                    t_zones = torch.from_numpy(zones).to(self.device)
                    t_owners = torch.from_numpy(owners).to(self.device)
                    t_scalars = torch.from_numpy(scalars).to(self.device)
                    t_glob = torch.from_numpy(globals_np).to(self.device)
                    if self.use_amp:
                        with torch.amp.autocast(device_type="cuda", dtype=torch.float16):
                            _, fused = self.model.encode_observation_tokens(t_cids, t_zones, t_owners, t_scalars, t_glob)
                            vals_t = self.model.value_head(self.model.value_dropout(fused)).squeeze(-1)
                    else:
                        _, fused = self.model.encode_observation_tokens(t_cids, t_zones, t_owners, t_scalars, t_glob)
                        vals_t = self.model.value_head(self.model.value_dropout(fused)).squeeze(-1)
                    vals_np = vals_t.float().detach().cpu().numpy().reshape(-1)
            except Exception as e:
                logger.error(f"Erro em _process_obs_val_batch: {e}", exc_info=True)
                vals_np = np.zeros(total_n, dtype=np.float32)

        offset = 0
        for (conn, _), sz in zip(obs_requests, sizes):
            try:
                conn.send([float(v) for v in vals_np[offset : offset + sz]])
            except Exception as e:
                logger.warning(f"Erro ao despachar resposta obs_val: {e}")
            offset += sz

    def _process_unc_requests(self, unc_requests: List[Tuple[connection.Connection, Tuple]]) -> None:
        """Executa predict_value_with_uncertainty para requisições 'infer_unc'."""
        for conn, (s_np, num_samples) in unc_requests:
            try:
                if self.model is not None and hasattr(self.model, "predict_value_with_uncertainty"):
                    res = self.model.predict_value_with_uncertainty(
                        s_np, num_samples=num_samples, device=str(self.device)
                    )
                else:
                    res = (0.0, 0.0)
                conn.send((float(res[0]), float(res[1])))
            except Exception as e:
                logger.warning(f"Erro em _process_unc_requests: {e}")
                try:
                    conn.send((0.0, 0.0))
                except Exception:
                    pass
