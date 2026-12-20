"""
ai/mcts/ismcts.py
=================
ISMCTSEngine: Information Set MCTS para jogos de informação imperfeita (Flesh and Blood).

Estratégia:
  1. Gera W mundos determinizados preenchendo a mão oculta do oponente.
  2. Em cada mundo, roda MCTSEngine com batch leaf evaluation.
  3. Agrega votos: a ação com maior total de visit_counts entre mundos é escolhida.

Número de mundos: calculado em startup via hardware scan (_probe_inference_latency_ms)
e armazenado em SETTINGS.ismcts_worlds — proporcional à latência real medida.

Referência: Cowling, Powley & Whitehouse (2012), IEEE Transactions on Games.
"""

import os
import random
import multiprocessing as mp
import concurrent.futures
import numpy as np
from typing import Dict, Any, List, Optional, Tuple

from ai.model import FaBPolicyValueNetwork
from ai.logger import get_logger
from .node import MCTSNode
from .standard_mcts import MCTSEngine, _get_c_puct
from .world_generator import generate_worlds, resample_from_infostate
from .inference_server import BatchedInferenceServer, RemoteModelProxy

logger = get_logger("mcts")


def _get_ismcts_worlds() -> int:
    """Retorna número de mundos ISMCTS calculado por hardware scan no startup."""
    try:
        from config.settings import SETTINGS
        return SETTINGS.ismcts_worlds
    except Exception as e:
        logger.warning(f"Erro em _get_ismcts_worlds: {e}. Usando fallback 4.")
        return 4


def calculate_adaptive_mcts_budget(
    base_sims: int,
    legal_actions: List[Dict[str, Any]],
    priors: Optional[np.ndarray] = None,
    delta_eval: Optional[float] = None,
    state: Optional[Dict[str, Any]] = None,
    is_critical: Optional[bool] = None,
    value_uncertainty: Optional[float] = None,
) -> int:
    """
    Calcula dinamicamente o orçamento adaptativo de simulações MCTS/ISMCTS.
    O valor base_sims configurado pelo usuário serve como piso/referência.

    Variação dinâmica:
      - 1 ação legal: min(3, base_sims) para acelerar decisão forçada.
      - 2 ações com escolha trivial: max(5, int(base_sims * 0.6)) (ou min(3, base_sims) se base < 5).
      - Alta incerteza (entropia >= 0.85, Delta-Eval >= 1.5, MC Dropout sigma >= 0.20 ou letalidade crítica HP <= 6):
        escalona para int(base_sims * 1.5) ou até int(base_sims * 2.0).
      - Turnos normais: respeita rigorosamente base_sims configurado pelo usuário.
    """
    if base_sims <= 0:
        return 0

    num_legal = len(legal_actions)
    if num_legal == 0:
        return 0
    if num_legal == 1:
        return min(3, base_sims)

    # Detecção de escolha trivial com 2 ações
    is_trivial = False
    if num_legal == 2:
        s0 = float(legal_actions[0].get("score", 0.0))
        s1 = float(legal_actions[1].get("score", 0.0))
        if abs(s0 - s1) >= 15.0 or (s0 > 0 and s1 == 0 and legal_actions[1].get("type") == "pass_priority"):
            is_trivial = True

    # Detecção de momento crítico de letalidade
    critical_lethality = bool(is_critical)
    bot_hp, opp_hp = 40, 40
    if state is not None:
        try:
            bot_hp = int(state.get("playerHealth", state.get("yourHealth", 40)))
            opp_hp = int(state.get("opponentHealth", state.get("theirHealth", 40)))
            if bot_hp <= 6 or opp_hp <= 6 or state.get("is_lethal_danger", False):
                critical_lethality = True
        except (ValueError, TypeError):
            pass

    # Detecção de alta incerteza nos priors da política (entropia alta)
    high_entropy = False
    if priors is not None and num_legal >= 2:
        try:
            # Vetor perfeitamente uniforme indica fallback de modelo não inicializado
            if not np.allclose(priors, priors[0]):
                p_vals = []
                if len(priors) == num_legal:
                    p_vals = [float(p) for p in priors]
                elif len(priors) >= 32:
                    for act in legal_actions:
                        m = act.get("mode", 99)
                        idx = min(m, len(priors) - 1) if m < len(priors) else 0
                        p_vals.append(float(priors[idx]))
                if len(p_vals) >= 2:
                    p_arr = np.array(p_vals, dtype=np.float32)
                    p_sum = p_arr.sum()
                    if p_sum > 0:
                        p_norm = p_arr / p_sum
                        ent = float(-np.sum(p_norm * np.log(p_norm + 1e-9)))
                        max_ent = float(np.log(len(p_vals)))
                        if max_ent > 0 and (ent / max_ent) >= 0.85:
                            high_entropy = True
        except Exception:
            pass

    # Detecção de Delta-Eval >= 1.5
    high_delta = bool(delta_eval is not None and abs(float(delta_eval)) >= 1.5)

    # Detecção de alta incerteza Bayesiana (Monte Carlo Dropout no Value Head)
    high_uncertainty_value = bool(value_uncertainty is not None and float(value_uncertainty) >= 0.20)
    extreme_uncertainty_value = bool(value_uncertainty is not None and float(value_uncertainty) >= 0.35)

    # Escolha trivial em turno sem perigo nem incerteza: reduz simulações
    if is_trivial and not critical_lethality and not high_entropy and not high_delta and not high_uncertainty_value:
        return max(5, int(base_sims * 0.6)) if base_sims >= 5 else min(3, base_sims)

    # Alta incerteza ou criticidade: escala para cima
    if extreme_uncertainty_value or (critical_lethality and (high_entropy or high_delta or high_uncertainty_value or bot_hp <= 3 or opp_hp <= 3)) or (delta_eval is not None and abs(float(delta_eval)) >= 2.0):
        return max(base_sims, int(base_sims * 2.0))
    elif critical_lethality or high_entropy or high_delta or high_uncertainty_value:
        return max(base_sims, int(base_sims * 1.5))

    # Turnos normais: respeita rigorosamente base_sims
    return base_sims


def _extract_level1_summary(
    root: MCTSNode,
    best_idx: int,
    world_idx: int,
) -> Dict[str, Any]:
    """
    Extrai o resumo de Nível 1 (Escolha C):
    Estatísticas da Raiz e de seus Filhos Diretos (ações imediatas).
    Payload leve e eficiente para IPC entre processos.
    """
    children_stats: Dict[int, Dict[str, Any]] = {}
    for act_idx, child in root.children.items():
        if act_idx >= 0:
            children_stats[act_idx] = {
                "action_id": child.action_id,
                "action_name": child.action_name,
                "visit_count": child.visit_count,
                "value_sum": float(child.value_sum),
                "q_value": float(child.q_value),
                "prior": float(child.prior),
            }

    return {
        "world_idx": world_idx,
        "best_idx": best_idx,
        "root_stats": {
            "visit_count": root.visit_count,
            "value_sum": float(root.value_sum),
            "q_value": float(root.q_value),
        },
        "children_stats": children_stats,
    }


def _ismcts_worker_process(
    conn,
    world_idx: int,
    world_state: Dict[str, Any],
    legal_actions: List[Dict[str, Any]],
    num_simulations: int,
    training_mode: bool,
    c_puct: float,
    state_vec: np.ndarray,
    priors: Optional[np.ndarray] = None,
    base_value: Optional[float] = None,
) -> None:
    """
    Função de execução do Worker (Actor) em processo isolado.
    Utiliza RemoteModelProxy para delegar inferência ao processo principal via Pipe.
    Garante isolamento completo da GPU/CUDA no worker.
    """
    os.environ["CUDA_VISIBLE_DEVICES"] = ""

    try:
        proxy = RemoteModelProxy(conn)
        mcts = MCTSEngine(
            model=proxy,
            device="cpu",
            c_puct=c_puct,
            single_player_tree=True,
        )

        num_legal = len(legal_actions)
        if num_legal == 0:
            conn.send(("done", {
                "world_idx": world_idx,
                "best_idx": 0,
                "root_stats": {},
                "children_stats": {},
            }))
            return

        if priors is None or base_value is None:
            priors, base_value = mcts._evaluate(state_vec)

        root = MCTSNode(prior=1.0)
        mcts._expand(root, legal_actions, priors, state=world_state)

        if training_mode and root.children:
            mcts._add_dirichlet_noise(root, len(root.children) + len(root.pending))

        kids = list(root.children.values())
        leaf_vals = mcts._batch_evaluate_leaves(
            root_state_vec=state_vec,
            nodes=kids,
            base_value=base_value,
            state=world_state,
            legal_actions=legal_actions,
            world_seed=world_idx,
        )
        vals_map = {c.action_id: val for c, val in zip(kids, leaf_vals)}

        for sim_idx in range(num_simulations):
            mcts._progressive_widen(root, sim_idx)
            node = mcts._select(root)
            mcts._backpropagate(node, vals_map.get(node.action_id, base_value))

        best_idx = mcts._select_action(root, legal_actions, training_mode)
        summary = _extract_level1_summary(root, best_idx, world_idx)
        conn.send(("done", summary))

    except Exception as e:
        logger.error(f"Erro no worker ISMCTS mundo {world_idx}: {e}", exc_info=True)
        try:
            conn.send(("done", {
                "world_idx": world_idx,
                "best_idx": 0,
                "root_stats": {},
                "children_stats": {},
                "error": str(e),
            }))
        except Exception:
            pass
    finally:
        try:
            conn.close()
        except Exception:
            pass


def _ismcts_direct_gpu_worker_process(
    conn,
    world_idx: int,
    world_state: Dict[str, Any],
    legal_actions: List[Dict[str, Any]],
    num_simulations: int,
    training_mode: bool,
    c_puct: float,
    state_vec: np.ndarray,
    device: str,
    model: Optional[Any] = None,
    priors: Optional[np.ndarray] = None,
    base_value: Optional[float] = None,
) -> None:
    """
    Função de execução do Worker direct_gpu em processo isolado.
    Executa a inferência MCTS diretamente na GPU sem IPC com o processo pai.
    """
    try:
        if model is not None:
            try:
                if hasattr(model, "to"):
                    model = model.to(device)
                if hasattr(model, "eval"):
                    model.eval()
            except Exception:
                pass

        mcts = MCTSEngine(
            model=model,
            device=device,
            c_puct=c_puct,
            single_player_tree=True,
        )

        num_legal = len(legal_actions)
        if num_legal == 0:
            conn.send(("done", {
                "world_idx": world_idx,
                "best_idx": 0,
                "root_stats": {},
                "children_stats": {},
            }))
            return

        if priors is None or base_value is None:
            priors, base_value = mcts._evaluate(state_vec)

        root = MCTSNode(prior=1.0)
        mcts._expand(root, legal_actions, priors, state=world_state)

        if training_mode and root.children:
            mcts._add_dirichlet_noise(root, len(root.children) + len(root.pending))

        kids = list(root.children.values())
        leaf_vals = mcts._batch_evaluate_leaves(
            root_state_vec=state_vec,
            nodes=kids,
            base_value=base_value,
            state=world_state,
            legal_actions=legal_actions,
            world_seed=world_idx,
        )
        vals_map = {c.action_id: val for c, val in zip(kids, leaf_vals)}

        for sim_idx in range(num_simulations):
            mcts._progressive_widen(root, sim_idx)
            node = mcts._select(root)
            mcts._backpropagate(node, vals_map.get(node.action_id, base_value))

        best_idx = mcts._select_action(root, legal_actions, training_mode)
        summary = _extract_level1_summary(root, best_idx, world_idx)
        conn.send(("done", summary))

    except Exception as e:
        logger.error(f"Erro no worker direct_gpu ISMCTS mundo {world_idx}: {e}", exc_info=True)
        try:
            conn.send(("done", {
                "world_idx": world_idx,
                "best_idx": 0,
                "root_stats": {},
                "children_stats": {},
                "error": str(e),
            }))
        except Exception:
            pass
    finally:
        try:
            conn.close()
        except Exception:
            pass


class ISMCTSEngine:
    """
    Information Set MCTS para Flesh and Blood (informação imperfeita).

    Estratégia:
      1. Gera W mundos determinizados preenchendo a mão oculta do oponente.
      2. Em cada mundo, roda MCTSEngine com batch leaf evaluation.
      3. Agrega votos: a ação com maior total de visit_counts entre mundos é escolhida.

    Número de mundos: calculado em startup via hardware scan (_probe_inference_latency_ms)
    e armazenado em SETTINGS.ismcts_worlds — proporcional à latência real medida.

    Referência: Cowling, Powley & Whitehouse (2012), IEEE Transactions on Games.
    """

    def __init__(
        self,
        model: Optional[FaBPolicyValueNetwork] = None,
        device: str = "cpu",
        c_puct: Optional[float] = None,
        num_worlds: Optional[int] = None,
        concurrency_mode: Optional[str] = None,
    ):
        self.model            = model
        self.device           = device
        self.c_puct           = c_puct if c_puct is not None else _get_c_puct()
        self.num_worlds       = num_worlds if num_worlds is not None else _get_ismcts_worlds()
        self.concurrency_mode = concurrency_mode
        self._cached_cpu_model: Optional[Any] = None
        self.last_policy_k: np.ndarray = np.zeros(0, dtype=np.float32)

        self._mcts = MCTSEngine(
            model=model,
            device=device,
            c_puct=self.c_puct,
            single_player_tree=True,
        )

    def set_model(self, model: FaBPolicyValueNetwork, device: str = None) -> None:
        self.model            = model
        self.device           = device or self.device
        self._mcts.model      = model
        self._mcts.device     = self.device
        self._cached_cpu_model = None

    def _get_worker_model_for_direct_gpu(self) -> Optional[Any]:
        """
        Retorna uma versão segura para IPC/spawn do modelo (em CPU).
        No WSL2/Linux, passar tensores CUDA diretamente entre processos spawnados
        falha com 'CUDA error: invalid resource handle' devido a limitações de CUDA IPC.
        Garante que o modelo seja transmitido com tensores na CPU,
        permitindo que o worker faça model.to(device) em seu próprio contexto de processo.
        """
        if self.model is None:
            return None
        if not hasattr(self.model, "parameters"):
            return self.model
        try:
            has_cuda = any(getattr(p, "is_cuda", False) for p in self.model.parameters())
            if not has_cuda:
                return self.model
        except Exception:
            return self.model

        if self._cached_cpu_model is not None:
            try:
                self._cached_cpu_model.load_state_dict(
                    {k: v.cpu() for k, v in self.model.state_dict().items()}
                )
                return self._cached_cpu_model
            except Exception:
                self._cached_cpu_model = None

        try:
            from ai.model import FaBCardTransformerNetwork
            cpu_model = FaBCardTransformerNetwork()
            cpu_state = {k: v.detach().cpu() for k, v in self.model.state_dict().items()}
            cpu_model.load_state_dict(cpu_state)
            self._cached_cpu_model = cpu_model
            return self._cached_cpu_model
        except Exception as e:
            logger.warning(f"Aviso ao preparar modelo CPU para worker direct_gpu: {e}")
            return self.model

    # ── API pública ────────────────────────────────────────────────

    def search_ismcts(
        self,
        state: Dict[str, Any],
        legal_actions: List[Dict[str, Any]],
        num_simulations: int = 25,
        training_mode: bool = False,
        use_multiprocessing: Optional[bool] = None,
        concurrency_mode: Optional[str] = None,
        adaptive_budget: bool = True,
        delta_eval: Optional[float] = None,
        is_critical: Optional[bool] = None,
    ) -> Tuple[int, np.ndarray, Dict[str, Any]]:
        """
        Executa ISMCTS via Concorrência Híbrida e retorna (best_idx, policy_dist, ismcts_log).

        Modos suportados (concurrency_mode):
          - 'threads' (Padrão/Estável): ThreadPoolExecutor in-process com 0 MB de overhead de processos.
          - 'multiprocessing': Pipeline Actor-Evaluator com mp.get_context("spawn") e BatchedInferenceServer via Pipes.
          - 'direct_gpu': Workers spawnados executando diretamente na GPU sem IPC.
          - 'sequential': Loop sequencial simples in-process para 1 mundo por vez.

        Returns:
            best_action_idx : Índice da melhor ação em `legal_actions`.
            policy_dist     : np.ndarray (32,) distribuição de votos normalizada.
            ismcts_log      : Dict com diagnóstico completo e estatísticas de Nível 1.
        """
        num_legal = len(legal_actions)
        if num_legal == 0:
            self.last_policy_k = np.zeros(0, dtype=np.float32)
            return 0, np.zeros(32, dtype=np.float32), {}

        base_simulations_input = num_simulations
        state_vec = FaBPolicyValueNetwork.extract_state_vector(state)

        # ── Avaliação Raiz Única & Orçamento Adaptativo de MCTS ─────
        # Os mundos determinizados diferem apenas na mão oculta do oponente,
        # a qual não é codificada no vetor de estado raiz. Avaliamos a raiz 1 única vez.
        root_priors, root_base_value = self._mcts._evaluate(state_vec)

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
            num_simulations = calculate_adaptive_mcts_budget(
                base_sims=num_simulations,
                legal_actions=legal_actions,
                priors=root_priors,
                delta_eval=delta_eval,
                state=state,
                is_critical=is_critical,
                value_uncertainty=val_uncertainty,
            )

        worlds = generate_worlds(state=state, opp_hand_count=None, num_worlds=self.num_worlds)
        actual_worlds = len(worlds)
        if actual_worlds == 0:
            self.last_policy_k = np.full(num_legal, 1.0 / num_legal, dtype=np.float32)
            return 0, np.zeros(32, dtype=np.float32), {}

        # Resolução do modo de concorrência ativo
        mode = concurrency_mode or self.concurrency_mode
        if mode is None:
            if use_multiprocessing is not None:
                mode = "multiprocessing" if use_multiprocessing else "sequential"
            else:
                try:
                    from config.settings import SETTINGS
                    mode = getattr(SETTINGS, "default_ismcts_concurrency", "threads")
                except Exception:
                    mode = "threads"

        mode = str(mode).lower()
        if mode not in ("threads", "multiprocessing", "direct_gpu", "sequential"):
            mode = "threads"

        results: List[Dict[str, Any]] = []

        if mode == "threads":
            try:
                import os
                max_cores = max(2, (os.cpu_count() or 4) - 1)  # Save 1 core for OS/Simulators
                max_workers = min(max_cores, actual_worlds)
                with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
                    futures = [
                        executor.submit(
                            self._run_world_mcts,
                            world_state=world_state,
                            legal_actions=legal_actions,
                            num_simulations=num_simulations,
                            training_mode=training_mode,
                            state_vec=state_vec,
                            world_seed=idx,
                            priors=root_priors,
                            base_value=root_base_value,
                        )
                        for idx, world_state in enumerate(worlds)
                    ]
                    for idx, future in enumerate(futures):
                        try:
                            best_idx_w, root = future.result()
                            results.append(_extract_level1_summary(root, best_idx_w, idx))
                        except Exception as e:
                            logger.error(f"Erro no thread worker ISMCTS mundo {idx}: {e}", exc_info=True)
            except Exception as e:
                logger.error(f"Falha no modo threads do ISMCTS: {e}. Executando fallback.", exc_info=True)
                results = []

        elif mode == "multiprocessing":
            ctx = mp.get_context("spawn")
            server_pipes = []
            worker_pipes = []
            processes = []

            try:
                for idx, world_state in enumerate(worlds):
                    p_serv, p_work = ctx.Pipe(duplex=True)
                    server_pipes.append(p_serv)
                    worker_pipes.append(p_work)

                    proc = ctx.Process(
                        target=_ismcts_worker_process,
                        args=(
                            p_work,
                            idx,
                            world_state,
                            legal_actions,
                            num_simulations,
                            training_mode,
                            self.c_puct,
                            state_vec,
                            root_priors,
                            root_base_value,
                        ),
                    )
                    processes.append(proc)
                    proc.start()

                # Fecha referências do processo pai para os pipes dos workers
                for p_work in worker_pipes:
                    try:
                        p_work.close()
                    except Exception:
                        pass
                worker_pipes.clear()

                server = BatchedInferenceServer(model=self.model, device=self.device)
                results = server.serve(server_pipes, timeout=30.0)

            except Exception as e:
                logger.error(f"Falha na execução Actor-Evaluator do ISMCTS: {e}. Executando fallback.", exc_info=True)
                results = []
            finally:
                for p in worker_pipes:
                    try:
                        p.close()
                    except Exception:
                        pass
                for proc in processes:
                    proc.join(timeout=1.0)
                    if proc.is_alive():
                        proc.terminate()
                        proc.join(timeout=0.5)
                        if proc.is_alive():
                            proc.kill()
                            proc.join(timeout=0.2)
                        if proc.is_alive():
                            proc.kill()
                            proc.join(timeout=0.2)
                for p in server_pipes:
                    try:
                        p.close()
                    except Exception:
                        pass

        elif mode == "direct_gpu":
            ctx = mp.get_context("spawn")
            server_pipes = []
            worker_pipes = []
            processes = []

            # Obtém versão segura em CPU do modelo para evitar erro de CUDA IPC no spawn
            worker_model = self._get_worker_model_for_direct_gpu()

            try:
                for idx, world_state in enumerate(worlds):
                    p_serv, p_work = ctx.Pipe(duplex=True)
                    server_pipes.append(p_serv)
                    worker_pipes.append(p_work)

                    proc = ctx.Process(
                        target=_ismcts_direct_gpu_worker_process,
                        args=(
                            p_work,
                            idx,
                            world_state,
                            legal_actions,
                            num_simulations,
                            training_mode,
                            self.c_puct,
                            state_vec,
                            self.device,
                            worker_model,
                            root_priors,
                            root_base_value,
                        ),
                    )
                    processes.append(proc)
                    proc.start()

                for p_work in worker_pipes:
                    try:
                        p_work.close()
                    except Exception:
                        pass
                worker_pipes.clear()

                results = []
                for p_serv in server_pipes:
                    try:
                        if p_serv.poll(timeout=30.0):
                            msg = p_serv.recv()
                            if isinstance(msg, tuple) and len(msg) == 2 and msg[0] == "done":
                                results.append(msg[1])
                    except Exception as e:
                        logger.error(f"Erro ao coletar resultado direct_gpu: {e}")

            except Exception as e:
                logger.error(f"Falha na execução direct_gpu do ISMCTS: {e}. Executando fallback.", exc_info=True)
                results = []
            finally:
                for p in worker_pipes:
                    try:
                        p.close()
                    except Exception:
                        pass
                for proc in processes:
                    proc.join(timeout=1.0)
                    if proc.is_alive():
                        proc.terminate()
                        proc.join(timeout=0.5)
                        if proc.is_alive():
                            proc.kill()
                            proc.join(timeout=0.2)
                        if proc.is_alive():
                            proc.kill()
                            proc.join(timeout=0.2)
                for p in server_pipes:
                    try:
                        p.close()
                    except Exception:
                        pass

        elif mode == "sequential":
            results = []
            for idx, world_state in enumerate(worlds):
                best_idx_w, root = self._run_world_mcts(
                    world_state=world_state,
                    legal_actions=legal_actions,
                    num_simulations=num_simulations,
                    training_mode=training_mode,
                    state_vec=state_vec,
                    world_seed=idx,
                    priors=root_priors,
                    base_value=root_base_value,
                )
                results.append(_extract_level1_summary(root, best_idx_w, idx))

        # Fallback sequencial / in-process se nenhum resultado válido for retornado
        used_fallback = False
        if not results or not any(s.get("children_stats") for s in results):
            used_fallback = True
            logger.warning(f"ISMCTS modo '{mode}' não retornou resultados válidos. Executando fallback sequencial.")
            results = []
            for idx, world_state in enumerate(worlds):
                best_idx_w, root = self._run_world_mcts(
                    world_state=world_state,
                    legal_actions=legal_actions,
                    num_simulations=num_simulations,
                    training_mode=training_mode,
                    state_vec=state_vec,
                    world_seed=idx,
                    priors=root_priors,
                    base_value=root_base_value,
                )
                results.append(_extract_level1_summary(root, best_idx_w, idx))

        # ── Agregação de Votos e Estatísticas Nível 1 ───────────────
        vote_counts: Dict[int, int] = {i: 0 for i in range(num_legal)}
        q_value_sums: Dict[int, float] = {i: 0.0 for i in range(num_legal)}
        prior_sums: Dict[int, float] = {i: 0.0 for i in range(num_legal)}
        world_counts: Dict[int, int] = {i: 0 for i in range(num_legal)}

        for summary in results:
            children_stats = summary.get("children_stats", {})
            for act_idx_raw, stats in children_stats.items():
                try:
                    act_idx = int(act_idx_raw)
                except (ValueError, TypeError):
                    continue
                if 0 <= act_idx < num_legal:
                    vc = stats.get("visit_count", 0)
                    vote_counts[act_idx] += vc
                    q_value_sums[act_idx] += stats.get("q_value", 0.0)
                    prior_sums[act_idx] += stats.get("prior", 0.0)
                    world_counts[act_idx] += 1

        total_votes = sum(vote_counts.values())
        policy_dist = np.zeros(32, dtype=np.float32)
        policy_k = np.zeros(num_legal, dtype=np.float32)
        best_idx, best_votes = 0, -1

        if total_votes > 0:
            for idx, votes in vote_counts.items():
                if idx < num_legal:
                    act_mode = legal_actions[idx].get("mode", 99)
                    dist_idx = min(act_mode, 31) if act_mode < 32 else (act_mode % 32)
                    policy_dist[dist_idx] += votes / total_votes
                    policy_k[idx] = votes / total_votes
            
            best_idx = max(vote_counts.keys(), key=lambda i: vote_counts[i] + 0.3 * (q_value_sums.get(i, 0.0) / max(1, vote_counts.get(i, 1))))
            best_votes = vote_counts[best_idx]
        else:
            # Fallback: heurística de scores táticos
            scored = sorted(enumerate(legal_actions), key=lambda x: x[1].get("score", 0), reverse=True)
            best_idx = scored[0][0] if scored else 0
            policy_k.fill(1.0 / num_legal)

        k_sum = float(policy_k.sum())
        if k_sum > 0:
            policy_k /= k_sum
        self.last_policy_k = policy_k

        confidence = best_votes / total_votes if total_votes > 0 else 0.0

        # ── Log de Diagnóstico e Telemetria Nível 1 ────────────────
        base_value = root_base_value
        action_names = [a.get("name", str(i)) for i, a in enumerate(legal_actions)]
        chosen_name = action_names[best_idx] if best_idx < len(action_names) else str(best_idx)

        level1_summary = {}
        for i in range(num_legal):
            act_name = action_names[i]
            cnt = max(world_counts.get(i, 0), 1)
            level1_summary[act_name] = {
                "action_id": i,
                "votes": vote_counts.get(i, 0),
                "mean_q": round(q_value_sums.get(i, 0.0) / cnt, 4),
                "mean_prior": round(prior_sums.get(i, 0.0) / cnt, 4),
            }

        ismcts_log = {
            "worlds_sampled"  : actual_worlds,
            "num_simulations" : num_simulations,
            "base_simulations": base_simulations_input,
            "candidates"      : action_names,
            "votes"           : {action_names[i]: vote_counts.get(i, 0) for i in range(num_legal)},
            "chosen"          : chosen_name,
            "chosen_idx"      : best_idx,
            "confidence"      : round(confidence, 4),
            "mcts_value_root" : round(float(base_value), 4),
            "total_votes"     : total_votes,
            "level1_summary"  : level1_summary,
            "concurrency_mode": mode,
            "fallback"        : used_fallback,
        }

        return best_idx, policy_dist, ismcts_log

    def _evaluate_obs_cached(
        self,
        state: Any,
        candidates: Optional[List[Dict[str, Any]]] = None,
    ) -> Tuple[np.ndarray, float]:
        """
        Avalia um estado usando o cache LRU de Observation (`obs.cache_key()`).
        Como `obs.cache_key()` ignora as cartas ocultas do oponente, estados com a mesma
        observação pública em mundos determinizados diferentes reutilizam a avaliação em O(1).
        """
        k_len = len(candidates) if candidates is not None else 0
        ck = self._mcts._get_obs_cache_key(state=state) + f":k={k_len}".encode()
        cached = self._mcts._cache_get(ck)
        if cached is not None:
            return cached

        if self._mcts._has_pointer_evaluate_decision():
            try:
                from ai.env import build_decision
                dec = build_decision(state, candidates=candidates, include_pass=(candidates is None))
                priors, val = self.model.evaluate_decision(dec, device=self.device)
                res = (np.asarray(priors, dtype=np.float32), float(val))
                self._mcts._cache_put(ck, res)
                return res
            except Exception:
                pass

        state_vec = FaBPolicyValueNetwork.extract_state_vector(state)
        priors, val = self._mcts._evaluate(state_vec)
        res = (np.asarray(priors, dtype=np.float32), float(val))
        self._mcts._cache_put(ck, res)
        return res

    @staticmethod
    def _canon_action_key(act: Dict[str, Any], occ_idx: int = 0) -> Tuple[str, str, int, int]:
        return (
            str(act.get("type", "")).lower(),
            str(act.get("name", act.get("cardNumber", ""))).lower(),
            int(act.get("mode", 99) or 99),
            int(occ_idx),
        )

    def _evaluate_leaf_value(self, state: Any) -> float:
        ck = self._mcts._get_obs_cache_key(state=state) + b":v"
        cached = self._mcts._cache_get(ck)
        if cached is not None:
            return float(cached[1])
        if self.model is not None and hasattr(self.model, "predict_observation_values"):
            try:
                val = float(self.model.predict_observation_values([state], device=self.device)[0])
                self._mcts._cache_put(ck, (np.zeros(0, dtype=np.float32), val))
                return val
            except Exception:
                pass
        _, val = self._evaluate_obs_cached(state)
        self._mcts._cache_put(ck, (np.zeros(0, dtype=np.float32), float(val)))
        return float(val)

    def _match_depth2_active(
        self,
        parent_node: MCTSNode,
        children_by_key: Dict[Tuple[str, str, int, int], MCTSNode],
        sub_actions: List[Dict[str, Any]],
        sub_priors: np.ndarray,
        sub_state: Any,
    ) -> List[Tuple[MCTSNode, Dict[str, Any]]]:
        seen: Dict[Tuple[str, str, int], int] = {}
        keys: List[Tuple[str, str, int, int]] = []
        for act in sub_actions:
            base = (str(act.get("type", "")).lower(), str(act.get("name", act.get("cardNumber", ""))).lower(), int(act.get("mode", 99) or 99))
            occ = seen.get(base, 0)
            seen[base] = occ + 1
            keys.append(self._canon_action_key(act, occ))

        if not parent_node.is_expanded:
            self._mcts._expand(parent_node, sub_actions, sub_priors, state=sub_state)
            for gc in parent_node.children.values():
                if 0 <= gc.action_id < len(keys):
                    children_by_key[keys[gc.action_id]] = gc
        else:
            self._mcts._progressive_widen(parent_node, parent_node.visit_count)

        pending_nodes = {gc for k, gc in parent_node.children.items() if k < 0}
        active_pairs: List[Tuple[MCTSNode, Dict[str, Any]]] = []
        for i, (ckey, act) in enumerate(zip(keys, sub_actions)):
            gc = children_by_key.get(ckey)
            if gc is not None:
                if gc not in pending_nodes:
                    active_pairs.append((gc, act))
            else:
                p_i = float(sub_priors[i]) if i < len(sub_priors) else (1.0 / max(1, len(sub_actions)))
                new_id = max((k for k in parent_node.children if k >= 0), default=-1) + 1
                gc = MCTSNode(prior=max(1e-6, p_i), parent=parent_node, action_id=new_id, action_name=str(act.get("name", i)))
                parent_node.children[new_id] = gc
                children_by_key[ckey] = gc
                active_pairs.append((gc, act))
        return active_pairs

    def search_single_tree_ismcts(
        self,
        state: Dict[str, Any],
        legal_actions: List[Dict[str, Any]],
        num_simulations: Optional[int] = None,
        training_mode: bool = False,
        max_depth: int = 2,
    ) -> Tuple[int, np.ndarray, Dict[str, Any]]:
        """
        Single-Tree Information Set MCTS baseado em OpenSpiel (open_spiel/algorithms/is_mcts.cc).

        - Mantém uma única árvore sobre conjuntos de informação (root compartilhada).
        - A cada simulação t, sorteia 1 mundo determinizado `world = resample_from_infostate(state, rng)`.
        - Incrementa `child.availability_count += 1` para ações disponíveis naquele mundo e seleciona
          maximizando `child.puct_score(root.visit_count, c_puct, use_availability=True)`.
        - Simula até `max_depth` com inversão de sinal 2P (`-v`) quando o jogador atuante na folha
          difere do jogador do nó (resolvendo o Bug B4).
        - Reutiliza avaliações via cache LRU por `obs.cache_key()`.
        """
        num_legal = len(legal_actions)
        if num_legal == 0:
            self.last_policy_k = np.zeros(0, dtype=np.float32)
            return 0, np.zeros(32, dtype=np.float32), {}

        if num_simulations is None:
            try:
                from config.settings import SETTINGS
                num_simulations = int(getattr(SETTINGS, "ismcts_simulations", 25))
            except Exception:
                num_simulations = 25
        base_simulations_input = int(num_simulations)

        from ai.game_simulator import GameSimulator
        from ai.mcts.state import ImmutableGameState

        root_priors, root_base_value = self._evaluate_obs_cached(state, candidates=legal_actions)

        root = MCTSNode(prior=1.0)
        self._mcts._expand(root, legal_actions, root_priors, state=state)

        if training_mode and root.children:
            self._mcts._add_dirichlet_noise(root, len(root.children) + len(root.pending))

        rng = random.Random()
        depth2_children_by_key: Dict[int, Dict[Tuple[str, str, int, int], MCTSNode]] = {}
        step_count = int(state.get("turnNo", state.get("currentTurn", state.get("step_count", 0))) or 0) if isinstance(state, (dict, ImmutableGameState)) else 0
        raw_phase = state.get("turnPhase", state.get("phase", "M"))
        if isinstance(raw_phase, dict) or isinstance(raw_phase, ImmutableGameState):
            raw_phase = raw_phase.get("turnPhase", "M")
        root_phase = str(raw_phase or "M").upper()

        for sim_idx in range(max(1, num_simulations)):
            self._mcts._progressive_widen(root, sim_idx)
            world = resample_from_infostate(state, rng=rng)

            active_children = [c for k, c in root.children.items() if k >= 0]
            if not active_children:
                break

            for child in active_children:
                child.availability_count += 1

            best_child = max(
                active_children,
                key=lambda c: c.puct_score(root.visit_count, c_puct=self.c_puct, use_availability=True),
            )
            act_1 = legal_actions[best_child.action_id]
            act_1_type = str(act_1.get("type", "")).lower()
            act_1_mode = int(act_1.get("mode", 99) or 99)
            is_pass_1 = act_1_type in ("pass", "pass_priority", "pass_block", "no_block", "end_turn") or act_1_mode in (99, 100, 101, 31)
            is_attack_1 = (
                root_phase == "M"
                and not is_pass_1
                and act_1_type not in ("equipment_ability", "weapon_buff", "hero_ability", "pitch", "arsenal")
                and int(act_1.get("power", act_1.get("attackPower", 0)) or 0) > 0
            )
            children_by_key = depth2_children_by_key.setdefault(best_child.action_id, {})

            if max_depth >= 2 and is_attack_1:
                # Nível 1: Declaração do ataque (sem desconto heurístico prematuro)
                next_world, _ = GameSimulator.simulate_step(
                    world,
                    act_1,
                    with_vector=False,
                    resolve_combat_heuristically=False,
                )
                # Transição 2P para o Defensor (acting_player = 2 != root_player = 1)
                def_state = ImmutableGameState({
                    "playerHero": next_world.get("opponentHero", "generic_hero"),
                    "opponentHero": next_world.get("playerHero", "generic_hero"),
                    "playerHealth": int(next_world.get("opponentHealth", 40)),
                    "opponentHealth": int(next_world.get("playerHealth", 40)),
                    "playerHand": next_world.get("opponentHand", ()),
                    "opponentHandCount": len(next_world.get("playerHand", ())),
                    "playerEquipment": next_world.get("opponentEquipment", ()),
                    "opponentEquipment": next_world.get("playerEquipment", ()),
                    "playerArsenal": next_world.get("opponentArsenal", next_world.get("opponentArse", ())),
                    "opponentArsenal": next_world.get("playerArsenal", next_world.get("playerArse", ())),
                    "playerDeck": next_world.get("opponentDeck", ()),
                    "opponentDeck": next_world.get("playerDeck", ()),
                    "playerDeckCount": int(next_world.get("opponentDeckCount", len(next_world.get("opponentDeck", ())))),
                    "opponentDeckCount": int(next_world.get("playerDeckCount", len(next_world.get("playerDeck", ())))),
                    "playerAuras": next_world.get("opponentAuras", ()),
                    "opponentAuras": next_world.get("playerAuras", ()),
                    "playerWeapons": next_world.get("opponentWeapons", ()),
                    "opponentWeapons": next_world.get("playerWeapons", ()),
                    "playerAllies": next_world.get("opponentAllies", ()),
                    "opponentAllies": next_world.get("playerAllies", ()),
                    "playerItems": next_world.get("opponentItems", ()),
                    "opponentItems": next_world.get("playerItems", ()),
                    "playerBanish": next_world.get("opponentBanish", ()),
                    "opponentBanish": next_world.get("playerBanish", ()),
                    "playerDiscard": next_world.get("opponentDiscard", ()),
                    "opponentDiscard": next_world.get("playerDiscard", ()),
                    "playerPitch": next_world.get("opponentPitch", ()),
                    "opponentPitch": next_world.get("playerPitch", ()),
                    "playerResources": (int(next_world.get("opponentResources", 0) or 0), 0),
                    "playerPitchCount": int(next_world.get("opponentPitchCount", len(next_world.get("opponentPitch", ()))) or 0),
                    "playerAP": int(next_world.get("opponentAP", 0) or 0),
                    "activeChainLink": next_world.get("activeChainLink", ImmutableGameState({})),
                    "turnPhase": "B",
                    "turnNo": step_count,
                })
                def_actions = GameSimulator.get_fast_legal_actions(def_state)
                def_priors, def_val = self._evaluate_obs_cached(def_state, candidates=def_actions)
                def_pairs = self._match_depth2_active(best_child, children_by_key, def_actions, def_priors, def_state)
                if def_pairs:
                    for gc, _ in def_pairs:
                        gc.availability_count += 1
                    chosen_def_node, def_act = max(
                        def_pairs,
                        key=lambda pair: pair[0].puct_score(best_child.visit_count, c_puct=self.c_puct, use_availability=True),
                    )
                    after_def, _ = GameSimulator.simulate_step(def_state, def_act, with_vector=False)
                    v_leaf_def = self._evaluate_leaf_value(after_def)
                    # Perspectiva do defensor (player 2): +v_leaf_def
                    chosen_def_node.visit_count += 1
                    chosen_def_node.value_sum += float(v_leaf_def)
                    # Backprop para o atacante (player 1 != player 2): inverte o sinal (-v_leaf_def)!
                    v_for_root = -float(v_leaf_def)
                else:
                    v_for_root = -float(def_val)
            else:
                next_world, _ = GameSimulator.simulate_step(world, act_1, with_vector=False)
                if max_depth >= 2 and not is_pass_1 and root_phase == "M" and int(next_world.get("playerAP", 0) or 0) > 0:
                    cont_actions = GameSimulator.get_fast_legal_actions(next_world)
                    cont_priors, cont_val = self._evaluate_obs_cached(next_world, candidates=cont_actions)
                    cont_pairs = self._match_depth2_active(best_child, children_by_key, cont_actions, cont_priors, next_world)
                    if cont_pairs:
                        for gc, _ in cont_pairs:
                            gc.availability_count += 1
                        chosen_cont, cont_act = max(
                            cont_pairs,
                            key=lambda pair: pair[0].puct_score(best_child.visit_count, c_puct=self.c_puct, use_availability=True),
                        )
                        after_cont, _ = GameSimulator.simulate_step(next_world, cont_act, with_vector=False)
                        v_leaf = self._evaluate_leaf_value(after_cont)
                        chosen_cont.visit_count += 1
                        chosen_cont.value_sum += float(v_leaf)
                        v_for_root = float(v_leaf)
                    else:
                        v_for_root = float(cont_val)
                else:
                    v_for_root = self._evaluate_leaf_value(next_world)

            best_child.visit_count += 1
            best_child.value_sum += v_for_root
            root.visit_count += 1
            root.value_sum += v_for_root

        # Agregação da política e log no formato exato de search_ismcts
        vote_counts: Dict[int, int] = {i: 0 for i in range(num_legal)}
        q_values: Dict[int, float] = {i: 0.0 for i in range(num_legal)}
        priors_map: Dict[int, float] = {i: 0.0 for i in range(num_legal)}

        for act_idx, child in root.children.items():
            if 0 <= act_idx < num_legal:
                vote_counts[act_idx] = int(child.visit_count)
                q_values[act_idx] = float(child.q_value)
                priors_map[act_idx] = float(child.prior)

        total_votes = sum(vote_counts.values())
        policy_dist = np.zeros(32, dtype=np.float32)
        policy_k = np.zeros(num_legal, dtype=np.float32)
        if total_votes > 0:
            for idx, votes in vote_counts.items():
                act_mode = int(legal_actions[idx].get("mode", 99) or 99)
                slot_idx = legal_actions[idx].get("slot_idx", legal_actions[idx].get("idx"))
                if act_mode == 27 and slot_idx is not None:
                    dist_idx = int(slot_idx) % 32
                else:
                    dist_idx = min(act_mode, 31) if act_mode < 32 else (act_mode % 32)
                policy_dist[dist_idx] += votes / total_votes
                policy_k[idx] = votes / total_votes
        else:
            policy_k.fill(1.0 / num_legal)
        k_sum = float(policy_k.sum())
        if k_sum > 0:
            policy_k /= k_sum
        self.last_policy_k = policy_k

        best_idx = self._mcts._select_action(root, legal_actions, training_mode, step_count=step_count)
        best_votes = vote_counts.get(best_idx, 0)
        confidence = best_votes / total_votes if total_votes > 0 else 0.0

        action_names = [a.get("name", str(i)) for i, a in enumerate(legal_actions)]
        chosen_name = action_names[best_idx] if best_idx < len(action_names) else str(best_idx)
        level1_summary = {
            action_names[i]: {
                "action_id": i,
                "votes": vote_counts.get(i, 0),
                "mean_q": round(q_values.get(i, 0.0), 4),
                "mean_prior": round(priors_map.get(i, 0.0), 4),
            }
            for i in range(num_legal)
        }

        ismcts_log = {
            "worlds_sampled": int(num_simulations),
            "num_simulations": int(num_simulations),
            "base_simulations": base_simulations_input,
            "candidates": action_names,
            "votes": {action_names[i]: vote_counts.get(i, 0) for i in range(num_legal)},
            "chosen": chosen_name,
            "chosen_idx": best_idx,
            "confidence": round(confidence, 4),
            "mcts_value_root": round(float(root_base_value), 4),
            "total_votes": total_votes,
            "level1_summary": level1_summary,
            "concurrency_mode": "single_tree",
            "fallback": False,
        }
        return best_idx, policy_dist, ismcts_log

    # ── Helpers internos ──────────────────────────────────────────

    def _run_world_mcts(
        self,
        world_state: Dict[str, Any],
        legal_actions: List[Dict[str, Any]],
        num_simulations: int,
        training_mode: bool,
        state_vec: np.ndarray,
        world_seed: int = 0,
        priors: Optional[np.ndarray] = None,
        base_value: Optional[float] = None,
    ) -> Tuple[int, MCTSNode]:
        """
        Executa MCTSEngine em um mundo determinizado com memoização de 1-ply.
        Retorna (best_idx, root) para extração de estatísticas e vote_counts.
        """
        num_legal = len(legal_actions)
        if num_legal == 0:
            return 0, MCTSNode(prior=1.0)

        if priors is None or base_value is None:
            priors, base_value = self._mcts._evaluate(state_vec)

        root = MCTSNode(prior=1.0)
        self._mcts._expand(root, legal_actions, priors, state=world_state)

        if training_mode and root.children:
            self._mcts._add_dirichlet_noise(root, len(root.children) + len(root.pending))

        # ── Memoização de 1-Ply: Avalia todos os nós candidatos em lote único ──
        # ponytail: como a árvore FaB opera em profundidade 1 determinística,
        # avaliamos os filhos (ativos e pendentes em root.children) em lote único.
        kids = list(root.children.values())
        leaf_vals = self._mcts._batch_evaluate_leaves(
            root_state_vec=state_vec,
            nodes=kids,
            base_value=base_value,
            state=world_state,
            legal_actions=legal_actions,
            world_seed=world_seed,
        )
        vals_map = {c.action_id: val for c, val in zip(kids, leaf_vals)}

        # ── Phase 1, 2, 3: Simulate, Evaluate, Backpropagate ──────
        for sim_idx in range(num_simulations):
            self._mcts._progressive_widen(root, sim_idx)
            node = self._mcts._select(root)
            self._mcts._backpropagate(node, vals_map.get(node.action_id, base_value))

        best_idx = self._mcts._select_action(root, legal_actions, training_mode)
        return best_idx, root

