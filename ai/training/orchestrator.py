"""
ai/training/orchestrator.py
===========================
GPUTrainingOrchestrator: Orquestrador de Treinamento Autônomo com GPU (PyTorch + CUDA).

Gerencia Self-Play paralelo, Replay Buffer e gradientes na GPU.
Todos os hiperparâmetros são lidos do config/settings.py com suporte a overrides da UI/CLI.
"""

import os
import sys
import time
import json
import threading
import subprocess
import shutil
import uuid
import math
import random
from collections import defaultdict
from typing import Dict, Any, List, Optional

import numpy as np
import torch
import torch.nn.functional as F

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from config.settings import SETTINGS
from ai.model import FaBPolicyValueNetwork, create_model, atomic_torch_save
from ai.experience_collector import get_global_buffer
from ai.training.matchup_engine import RoundRobinMatchupEngine

try:
    from ai.logger import get_logs_dir
except ImportError:
    def get_logs_dir() -> str:
        return os.environ.get("FAB_LOGS_DIR") or "logs"
import scripts.benchmark_sprt as _benchmark_sprt
from scripts.benchmark_sprt import run_paired_sprt_benchmark
_ORIG_RUN_PAIRED_SPRT = run_paired_sprt_benchmark
from ai.training.process_supervisor import (
    kill_active_processes,
    kill_orphan_bots,
    wait_for_processes,
    get_room_telemetry,
    get_room_summary_info,
    cleanup_stale_talishar_artifacts,
)


# ── Caminhos derivados do SETTINGS ───────────────────────────────
DATA_DIR      = os.path.join(BASE_DIR, "data")
METRICS_FILE  = os.path.join(DATA_DIR, "training_metrics.json")
os.makedirs(SETTINGS.checkpoint_dir, exist_ok=True)
os.makedirs(SETTINGS.parquet_export_dir, exist_ok=True)


class GPUTrainingOrchestrator:
    """
    Singleton que gerencia o loop de treinamento autônomo.
    """

    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    @classmethod
    def reset_instance(cls):
        """Reseta o singleton, útil para isolamento em testes unitários."""
        if cls._instance is not None:
            if hasattr(cls._instance, "stop"):
                cls._instance.stop()
            cls._instance = None

    def __init__(self):
        if getattr(self, "_initialized", False):
            return
        self._initialized = True
        self.is_running = False
        self.thread: Optional[threading.Thread] = None
        self.deck_rot_idx = 0
        self.matchup_engine = RoundRobinMatchupEngine()
        self._extra: Dict[str, Any] = {}
        self.teacher_kl_weight: float = float(getattr(SETTINGS, "teacher_kl_weight", 0.25))
        self.model: Optional[FaBPolicyValueNetwork] = None
        self._active_procs: List[tuple] = []
        self._proc_lock = threading.Lock()
        self._current_batch_rooms: List[tuple] = []
        self._recorded_rooms: set = set()

        # Stats expostos ao dashboard (via polling)
        self.stats: Dict[str, Any] = {
            "total_games":      0,
            "samples_collected":0,
            "epochs_completed": 0,
            "policy_loss":      0.0,
            "value_loss":       0.0,
            "total_loss":       0.0,
            "active_matchup":   "Aguardando início...",
            "last_summary":     "Nenhuma partida concluída nesta sessão.",
            "history":          [],
            "policy_entropy":   0.0,
            "value_mean":       0.0,
            "current_phase":    SETTINGS.current_phase,
            "device":           SETTINGS.device,
            "batch_size":       SETTINGS.batch_size,
            "num_workers":      SETTINGS.num_workers,
            "mcts_sims":        SETTINGS.mcts_simulations,
            "max_resources":    SETTINGS.max_resources_mode,
            "ismcts_concurrency": getattr(SETTINGS, "default_ismcts_concurrency", "threads"),
        }
        self.load_metrics()

    @property
    def config(self) -> Dict[str, Any]:
        """Retorna o dicionário de configurações ativas mesclando SETTINGS e overrides."""
        cfg = dict(self._extra)
        defaults = {
            "device":               SETTINGS.device,
            "num_workers":          SETTINGS.num_workers,
            "batch_size":           SETTINGS.batch_size,
            "learning_rate":        SETTINGS.learning_rate,
            "buffer_capacity":      SETTINGS.buffer_capacity,
            "mcts_sims":            SETTINGS.mcts_simulations,
            "fp16":                 SETTINGS.fp16,
            "save_interval_games":  SETTINGS.save_interval_games,
            "training_decks":       [],
            "ismcts_concurrency":   getattr(SETTINGS, "default_ismcts_concurrency", "threads"),
            "max_resources":        SETTINGS.max_resources_mode,
            "headless":             False,
            "max_epochs":           None,
            "bot_device":           None,
            "train_steps":          1,
            "matchup_mode":         "cross",
            "teacher_kl_weight":    getattr(self, "teacher_kl_weight", getattr(SETTINGS, "teacher_kl_weight", 0.25)),
            "batched_inference":    False,
            "league_play":          False,
            "league_prob":          0.25,
            "league_daemon":        False,
            "curriculum":           False,
            "sprt_max_pairs":       24,
            "sprt_interval_epochs": 5,
            "checkpoint_dir":       SETTINGS.checkpoint_dir,
        }
        for k, v in defaults.items():
            cfg.setdefault(k, v)
        return cfg

    # ── Métricas persistidas (API pública para dashboard) ────────

    def load_metrics(self):
        """Carrega métricas persistidas em disco."""
        if os.path.exists(METRICS_FILE):
            try:
                with open(METRICS_FILE, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                    for key in ("total_games", "samples_collected", "epochs_completed",
                                "policy_loss", "value_loss", "total_loss", "history",
                                "policy_entropy", "value_mean"):
                        if key in saved:
                            self.stats[key] = saved[key]
            except Exception:
                pass

    @staticmethod
    def _sanitize_for_json(obj: Any) -> Any:
        """Substitui NaN e inf por 0.0 recursivamente para garantir conformidade JSON."""
        if isinstance(obj, dict):
            return {k: GPUTrainingOrchestrator._sanitize_for_json(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [GPUTrainingOrchestrator._sanitize_for_json(v) for v in obj]
        elif isinstance(obj, float):
            if math.isnan(obj) or math.isinf(obj):
                return 0.0
            return obj
        return obj

    def save_metrics(self, save_checkpoint: bool = False):
        """Salva métricas em disco sem forçar escrita de checkpoints ou buffer pesado."""
        os.makedirs(DATA_DIR, exist_ok=True)
        try:
            clean_stats = self._sanitize_for_json(self.stats)
            tmp_file = f"{METRICS_FILE}.tmp_{os.getpid()}"
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(clean_stats, f, indent=2, ensure_ascii=False)
            os.replace(tmp_file, METRICS_FILE)
        except Exception as e:
            print(f"[Treinador] Erro ao salvar métricas: {e}", flush=True)

        # Salva o modelo e o buffer se explicitamente solicitado
        if save_checkpoint and self.model is not None:
            try:
                buffer = get_global_buffer(self.config.get("buffer_capacity", SETTINGS.buffer_capacity))
                self._save_checkpoint(self.model, buffer)
            except Exception as e:
                print(f"[Treinador] Aviso ao salvar checkpoint manual: {e}", flush=True)

    # Aliases privados para compatibilidade interna
    _load_metrics = load_metrics
    _save_metrics = save_metrics

    # ── Controle de Processos e Encerramento ───────────────────────

    def _kill_active_processes(self):
        """Encerra imediatamente todos os subprocessos ativos de bots."""
        kill_active_processes(self._active_procs, self._proc_lock)

    @staticmethod
    def _kill_orphan_bots():
        """Varre e finaliza quaisquer processos órfãos de bot_client.py."""
        kill_orphan_bots()

    # ── Controle externo ──────────────────────────────────────────

    def start(self, custom_config: Dict[str, Any] = None):
        """Inicia o loop de treinamento numa thread daemon."""
        if self.is_running:
            return
        self.is_running = True
        self._extra = custom_config or {}
        self.thread = threading.Thread(target=self._training_loop, daemon=True)
        self.thread.start()
        cfg = self.config
        mcts_info = cfg.get("mcts_sims", SETTINGS.mcts_simulations)
        b_dev = cfg.get("bot_device") or ("cuda:0" if cfg.get("headless") else "cpu")
        print(f"[Treinador] ▶ Iniciado | Dispositivo: {cfg['device']} | Batch: {cfg['batch_size']} | Workers: {cfg['num_workers']} | MCTS Sims: {mcts_info} | Bot Device: {b_dev}", flush=True)

    def stop(self):
        """Sinaliza parada e encerra imediatamente todos os subprocessos ativos."""
        self.is_running = False
        self._kill_active_processes()
        self._kill_orphan_bots()

        # Garantir que salas ativas sejam processadas com _update_elo
        for room_info in list(getattr(self, "_current_batch_rooms", [])):
            room_id, d1_slug, d2_slug = room_info[0], room_info[1], room_info[2]
            if room_id not in getattr(self, "_recorded_rooms", set()):
                self._update_elo(room_id, d1_slug, d2_slug)
                if hasattr(self, "_recorded_rooms"):
                    self._recorded_rooms.add(room_id)

        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1.5)
        print("[Treinador] ⏸ Treinamento pausado e processos limpos.", flush=True)

    # ── Loop principal ────────────────────────────────────────────

    def _training_loop(self):
        cfg = self.config
        device_str = cfg.get("device", SETTINGS.device)
        device = torch.device(device_str)
        self.model, _ = create_model(
            checkpoint_path=SETTINGS.teacher_checkpoint,
            device=str(device)
        )

        learning_rate = float(cfg.get("learning_rate", SETTINGS.learning_rate))
        optimizer = torch.optim.AdamW(
            self.model.parameters(),
            lr=learning_rate,
            weight_decay=SETTINGS.weight_decay,
        )
        scheduler = torch.optim.lr_scheduler.StepLR(
            optimizer,
            step_size=SETTINGS.lr_scheduler_step,
            gamma=SETTINGS.lr_scheduler_gamma,
        )
        use_fp16 = bool(cfg.get("fp16", SETTINGS.fp16)) and "cuda" in str(device)
        if hasattr(torch, "amp") and hasattr(torch.amp, "GradScaler"):
            scaler = torch.amp.GradScaler("cuda", enabled=use_fp16)
        else:
            scaler = torch.cuda.amp.GradScaler(enabled=use_fp16)

        # Restaura estado do otimizador/scheduler/scaler se disponível
        trainer_state_path = os.path.join(str(SETTINGS.checkpoint_dir), "trainer_state.pt")
        if os.path.exists(trainer_state_path):
            try:
                t_state = torch.load(trainer_state_path, map_location=device, weights_only=False)
                if isinstance(t_state, dict):
                    if "optimizer" in t_state:
                        optimizer.load_state_dict(t_state["optimizer"])
                    if "scheduler" in t_state:
                        scheduler.load_state_dict(t_state["scheduler"])
                    if "scaler" in t_state and t_state["scaler"] is not None:
                        scaler.load_state_dict(t_state["scaler"])
                    if "epoch" in t_state:
                        self.stats["epochs_completed"] = max(int(self.stats.get("epochs_completed", 0)), int(t_state["epoch"]))
                    if "total_games" in t_state:
                        self.stats["total_games"] = max(int(self.stats.get("total_games", 0)), int(t_state["total_games"]))
                    if "teacher_kl_weight" in t_state and "teacher_kl_weight" not in self._extra:
                        self.teacher_kl_weight = float(t_state["teacher_kl_weight"])
            except Exception as e:
                print(f"[Treinador] ⚠ Aviso ao restaurar trainer_state.pt (iniciando do zero): {e}", flush=True)

        def _build_trainer_state() -> Dict[str, Any]:
            return {
                "optimizer": optimizer.state_dict(),
                "scheduler": scheduler.state_dict(),
                "scaler": scaler.state_dict(),
                "epoch": int(self.stats.get("epochs_completed", 0)),
                "total_games": int(self.stats.get("total_games", 0)),
                "teacher_kl_weight": float(self.teacher_kl_weight),
            }

        buffer_cap = int(cfg.get("buffer_capacity", SETTINGS.buffer_capacity))
        os.environ["FAB_BUFFER_CAPACITY"] = str(buffer_cap)
        buffer = get_global_buffer(buffer_cap)
        self.stats["buffer_capacity"] = buffer_cap
        self.stats["ismcts_concurrency"] = str(cfg.get("ismcts_concurrency", getattr(SETTINGS, "default_ismcts_concurrency", "threads")))

        training_decks: List[str] = cfg.get("training_decks", [])
        num_workers = int(cfg.get("num_workers", SETTINGS.num_workers))
        batch_size = int(cfg.get("batch_size", SETTINGS.batch_size))
        save_interval = int(cfg.get("save_interval_games", SETTINGS.save_interval_games))

        py_bin = os.path.join(BASE_DIR, "venv", "bin", "python")
        if not os.path.exists(py_bin):
            py_bin = sys.executable

        games_since_save = 0
        last_saved_epoch = self.stats.get("epochs_completed", 0)
        sim2real_batch_count = 0
        consecutive_failed_batches = 0

        while self.is_running:
            cfg = self.config
            max_ep = cfg.get("max_epochs")
            if max_ep is not None and self.stats.get("epochs_completed", 0) >= int(max_ep):
                print(f"[Treinador] 🏁 Meta de {max_ep} época(s) atingida. Finalizando loop...", flush=True)
                self.is_running = False
                break

            # ── 1. Selecionar par de decks (rotativo) ──────────────
            decks_pool = training_decks or self._get_all_decks()

            batch_rooms: List[tuple] = []
            recorded_rooms = set()
            self._current_batch_rooms = batch_rooms
            self._recorded_rooms = recorded_rooms
            with self._proc_lock:
                self._active_procs = []

            mcts_sims_val = self.config.get("mcts_sims", 25)
            dev_val = self.config.get("device", "cuda:0")

            # Dispositivo dos bots:
            # - Em modo headless (threads em memória), bots compartilham com segurança o modelo na GPU.
            # - Em modo Sim2Real (múltiplos subprocessos), CPU evita degradação por CUDA context thrashing,
            #   a menos que explicitamente configurado pelo usuário.
            custom_bot_dev = self.config.get("bot_device")
            if custom_bot_dev:
                bot_device = custom_bot_dev
            elif cfg.get("headless"):
                bot_device = dev_val
            else:
                bot_device = "cpu"

            max_epochs_val = int(self.config.get("max_epochs") or 100)
            epoch_ratio = min(1.0, self.stats["epochs_completed"] / max(1, max_epochs_val))
            ismcts_concurrency_val = str(self.config.get("ismcts_concurrency", getattr(SETTINGS, "default_ismcts_concurrency", "threads")))
            bot_env = os.environ.copy()
            bot_env["TALISHAR_SKIP_GPU_PROBE"] = "1"

            headless_samples_ingested = 0
            if cfg.get("headless"):
                from ai.training.headless_env import HeadlessSelfPlayLoop
                import concurrent.futures

                use_batched = bool(cfg.get("batched_inference") or os.environ.get("FAB_BATCHED_INFERENCE") == "1")
                evaluator = None
                if use_batched:
                    from ai.mcts.batched_evaluator import ThreadBatchedEvaluator
                    evaluator = ThreadBatchedEvaluator(self.model, device=str(device))
                    loop_model = evaluator
                else:
                    loop_model = self.model

                try:
                    headless_env = HeadlessSelfPlayLoop(
                        loop_model,
                        mcts_sims=mcts_sims_val,
                        device=str(device),
                        training_mode=True,
                        use_ismcts=bool(cfg.get("use_ismcts", False)),
                    )
                except TypeError:
                    headless_env = HeadlessSelfPlayLoop(loop_model, mcts_sims=mcts_sims_val, device=str(device))
                futures = []
                future_to_room = {}
                try:
                    with concurrent.futures.ThreadPoolExecutor(max_workers=num_workers) as executor:
                        for _ in range(num_workers):
                            if not self.is_running:
                                break
                            d1, d2 = self._next_deck_pair(decks_pool)
                            room_id = f"Train_{uuid.uuid4().hex[:8]}"
                            batch_rooms.append((room_id, d1, d2))
                            opp_net = self._sample_league_opponent(cfg)
                            fut = executor.submit(headless_env.play_game, d1, d2, opp_net)
                            futures.append(fut)
                            future_to_room[fut] = (room_id, d1, d2)

                        if batch_rooms:
                            r0 = batch_rooms[0]
                            extra_label = f" (+{len(batch_rooms)-1} partidas)" if len(batch_rooms) > 1 else ""
                            self.stats["active_matchup"] = f"{r0[1]} vs {r0[2]}{extra_label} (Headless)"
                            print(f"[Treinador] ⚔️ Lote Headless: {len(batch_rooms)} partidas | Pareamento: {self.stats['active_matchup']}", flush=True)

                        # Espera a conclusão
                        completed_headless = 0
                        for future in concurrent.futures.as_completed(futures):
                            try:
                                traj, winner = future.result(timeout=SETTINGS.game_timeout_seconds)
                                completed_headless += 1
                                headless_samples_ingested += buffer.ingest_from_memory([(traj, winner)], epoch_ratio=epoch_ratio)
                                r_id, d1_s, d2_s = future_to_room[future]
                                recorded_rooms.add(r_id)
                                try:
                                    from stats_manager import update_match_result, get_expected_starting_health
                                    base_hp = int(get_expected_starting_health(d1_s)) if callable(get_expected_starting_health) else 40
                                    p1_hp = base_hp if winner == 1 else (0 if winner == 2 else base_hp // 2)
                                    p2_hp = base_hp if winner == 2 else (0 if winner == 1 else base_hp // 2)
                                    turns = max(1, len(traj) // 2) if isinstance(traj, list) else 1
                                    update_match_result(r_id, d1_s, d2_s, p1_hp, p2_hp, turns, int(winner or 0))
                                except Exception:
                                    pass
                                d_cnt = len(traj) if isinstance(traj, list) else "?"
                                w_label = f"Vencedor: {winner}" if winner else "Empate"
                                print(f"[Treinador] 🏁 Jogo Headless {completed_headless}/{len(futures)} concluído ({w_label}, {d_cnt} decisões)", flush=True)
                            except Exception as e:
                                print(f"[Treinador] Erro no headless worker: {e}", flush=True)

                finally:
                    if evaluator is not None:
                        evaluator.stop()

                num_finished = completed_headless
                self.stats["total_games"] += num_finished
                games_since_save += num_finished
                print(f"[Treinador] 🎮 Lote Headless concluído: {num_finished} partidas | +{headless_samples_ingested} amostras ingeridas | Total: {self.stats['total_games']} partidas", flush=True)

            else:
                cpu_cores = os.cpu_count() or 4
                total_active_bots = max(1, num_workers * 2)
                if torch.cuda.is_available() and (bot_device == "cuda" or str(bot_device).startswith("cuda")):
                    torch_threads = 1
                else:
                    torch_threads = max(1, cpu_cores // total_active_bots)

                bot_env["OMP_NUM_THREADS"] = str(torch_threads)
                bot_env["MKL_NUM_THREADS"] = str(torch_threads)
                bot_env["TORCH_NUM_THREADS"] = str(torch_threads)

                logs_dir = get_logs_dir()
                if not os.path.isabs(logs_dir):
                    logs_dir = os.path.join(BASE_DIR, logs_dir)
                os.makedirs(logs_dir, exist_ok=True)
                out_log_path = os.path.join(logs_dir, "bot_client_out.log")
                err_log_path = os.path.join(logs_dir, "bot_client_err.log")

                for _ in range(num_workers):
                    if not self.is_running:
                        break
                    d1, d2 = self._next_deck_pair(decks_pool)
                    room_id = f"Train_{uuid.uuid4().hex[:8]}"
                    cmd_prefix = ["nice", "-n", "10"] if (os.name != "nt" and shutil.which("nice")) else []
                    with open(out_log_path, "a") as out_f, open(err_log_path, "a") as err_f:
                        p1 = subprocess.Popen(
                            cmd_prefix + [
                                py_bin, os.path.join(BASE_DIR, "bot_client.py"),
                                "--room", room_id, "--deck", f"decks/{d1}.json",
                                "--role", "host",  "--name", "Bot1",
                                "--mcts-sims", str(mcts_sims_val),
                                "--device", str(bot_device),
                                "--buffer-capacity", str(buffer_cap),
                                "--epoch-ratio", str(epoch_ratio),
                                "--ismcts-concurrency", ismcts_concurrency_val,
                                "--torch-threads", str(torch_threads),
                            ],
                            cwd=BASE_DIR,
                            env=bot_env,
                            stdout=out_f,
                            stderr=err_f,
                        )
                    with self._proc_lock:
                        self._active_procs.append((p1, None))
                    time.sleep(0.2)
                    with open(out_log_path, "a") as out_f, open(err_log_path, "a") as err_f:
                        p2 = subprocess.Popen(
                            cmd_prefix + [
                                py_bin, os.path.join(BASE_DIR, "bot_client.py"),
                                "--room", room_id, "--deck", f"decks/{d2}.json",
                                "--role", "join",  "--name", "Bot2",
                                "--mcts-sims", str(mcts_sims_val),
                                "--device", str(bot_device),
                                "--buffer-capacity", str(buffer_cap),
                                "--epoch-ratio", str(epoch_ratio),
                                "--ismcts-concurrency", ismcts_concurrency_val,
                                "--torch-threads", str(torch_threads),
                            ],
                            cwd=BASE_DIR,
                            env=bot_env,
                            stdout=out_f,
                            stderr=err_f,
                        )
                    with self._proc_lock:
                        self._active_procs[-1] = (p1, p2)
                    batch_rooms.append((room_id, d1, d2))
                    # Espaçamento suave para não sobrecarregar o Apache/PHP
                    time.sleep(0.3)
    
                if not self.is_running:
                    self._kill_active_processes()
                    for room_id, d1_slug, d2_slug in batch_rooms:
                        if room_id not in recorded_rooms:
                            self._update_elo(room_id, d1_slug, d2_slug)
                            recorded_rooms.add(room_id)
                    break
    
                if batch_rooms:
                    r0 = batch_rooms[0]
                    extra_label = f" (+{len(batch_rooms)-1} partidas)" if len(batch_rooms) > 1 else ""
                    self.stats["active_matchup"] = f"{r0[1]} vs {r0[2]}{extra_label}"
                    print(f"[Treinador] ⚔️ Lote Sim2Real: {len(batch_rooms)} partidas no Talishar | Pareamento: {self.stats['active_matchup']}", flush=True)

                def _on_room_finished(idx: int, item: Any):
                    if idx < len(batch_rooms):
                        r_id, d1, d2 = batch_rooms[idx]
                        if r_id not in recorded_rooms:
                            self._update_elo(r_id, d1, d2)
                            recorded_rooms.add(r_id)
                            telem = get_room_telemetry(r_id, base_dir=BASE_DIR)
                            s_info = get_room_summary_info(r_id, base_dir=BASE_DIR)
                            gid = f"#{telem['game_id']}" if telem.get("game_id") else r_id[:10]
                            winner = s_info.get("winner") or "Concluída"
                            dur_str = f" em {s_info['duration']}" if s_info.get("duration") else (f" (T{telem['turn']})" if telem.get("turn") else "")
                            hps_str = f" [{s_info['p1_hp']} vs {s_info['p2_hp']}]" if s_info.get("p1_hp") else (f" [{telem['p1_hp']}v{telem['p2_hp']} HP]" if telem.get("p1_hp") is not None else "")
                            print(f"[Treinador] 🏁 Sala {gid} finalizada{dur_str}: {winner}{hps_str} | Progresso: {len(recorded_rooms)}/{len(batch_rooms)} concluídas", flush=True)

                # ── 2. Aguardar término das partidas (com timeout) ──────
                timeout = SETTINGS.game_timeout_seconds
                wait_for_processes(
                    self._active_procs,
                    timeout=timeout,
                    is_running_check=lambda: self.is_running,
                    check_interval=0.3,
                    proc_lock=self._proc_lock,
                    on_item_finished=_on_room_finished,
                    room_ids=[r[0] for r in batch_rooms],
                    stagnant_timeout=120.0,
                    progress_interval=8.0,
                )
    
                # Garante que nenhum processo deste lote continue vivo
                failed_procs = sum(1 for p1, p2 in self._active_procs if (p1 and p1.poll() not in (0, None)) or (p2 and p2.poll() not in (0, None)))
                num_finished = max(0, len(self._active_procs) - failed_procs)
                self._kill_active_processes()
    
                self.stats["total_games"] += num_finished
                games_since_save += num_finished

                if failed_procs > 0:
                    print(f"[Treinador] ⚠ {failed_procs} processo(s) de bot terminaram prematuramente. Verifique se o Talishar está em execução ou utilize '--headless' para treino autônomo em memória.", flush=True)
                else:
                    print(f"[Treinador] 🎮 Lote Sim2Real concluído: {num_finished} partidas finalizadas | Total: {self.stats['total_games']} partidas", flush=True)

                # Limpeza de artefatos do Talishar/Games por lote + varredura periódica TTL
                sim2real_batch_count += 1
                finished_game_ids = []
                for r_id, _, _ in batch_rooms:
                    gid_file = os.path.join(logs_dir, f"{r_id}_game_id.txt")
                    if os.path.exists(gid_file):
                        try:
                            with open(gid_file, "r", encoding="utf-8") as gf:
                                gid_val = gf.read().strip()
                                if gid_val:
                                    finished_game_ids.append(gid_val)
                        except Exception:
                            pass
                if finished_game_ids:
                    cleanup_stale_talishar_artifacts(base_dir=BASE_DIR, game_ids=finished_game_ids)
                if sim2real_batch_count % 20 == 0:
                    cleanup_stale_talishar_artifacts(base_dir=BASE_DIR)

                # Backoff exponencial limitado se todos os bots do lote falharem consecutivamente
                if batch_rooms and failed_procs == len(batch_rooms):
                    consecutive_failed_batches += 1
                    backoff_s = min(30.0, 2.0 * consecutive_failed_batches)
                    print(f"[Treinador] ⏳ Todos os bots falharam ({consecutive_failed_batches}x seguidas). Backoff de {backoff_s:.0f}s...", flush=True)
                    time.sleep(backoff_s)
                else:
                    consecutive_failed_batches = 0

            # ── 3. Atualizar ELO com resultados das partidas ────────
            for room_id, d1_slug, d2_slug in batch_rooms:
                if room_id not in recorded_rooms:
                    self._update_elo(room_id, d1_slug, d2_slug)
                    recorded_rooms.add(room_id)

            if not self.is_running:
                break

            # ── 4. Carregar último sumário de partida ───────────────
            if batch_rooms:
                last_room = batch_rooms[-1][0]
                summary_file = os.path.join(BASE_DIR, get_logs_dir(), f"{last_room}_summary.log")
                if os.path.exists(summary_file):
                    try:
                        with open(summary_file, "r", encoding="utf-8") as sf:
                            self.stats["last_summary"] = sf.read()
                    except Exception:
                        pass

            # ── 5. Ingerir trajetórias e passo de otimização ─────────
            trajectories_dir = os.path.join(BASE_DIR, "data", "trajectories")
            disk_ingested = 0 if cfg.get("headless") else buffer.ingest_trajectories(trajectories_dir)
            newly_ingested = disk_ingested + headless_samples_ingested
            self.stats["samples_collected"] = len(buffer)

            min_train = min(batch_size, max(32, len(buffer)))
            if len(buffer) >= min_train and len(buffer) >= 32:
                configured_steps = cfg.get("train_steps")
                if "train_steps" in self._extra and configured_steps is not None and int(configured_steps) > 0:
                    num_train_steps = int(configured_steps)
                else:
                    num_train_steps = max(int(configured_steps or 1), min(16, newly_ingested // max(1, batch_size)))
                for _ in range(num_train_steps):
                    loss_p, loss_v, loss_t, entropy, val_mean = self._train_step(
                        self.model, optimizer, scaler, buffer, device, batch_size, use_fp16, epoch_ratio=epoch_ratio
                    )
                scheduler.step()

                self.stats["epochs_completed"] += 1
                self.stats["policy_loss"]    = round(loss_p, 4)
                self.stats["value_loss"]     = round(loss_v, 4)
                self.stats["total_loss"]     = round(loss_t, 4)
                self.stats["policy_entropy"] = round(entropy, 4)
                self.stats["value_mean"]     = round(val_mean, 4)

                epoch_entry = {
                    "epoch":        self.stats["epochs_completed"],
                    "policy_loss":  self.stats["policy_loss"],
                    "value_loss":   self.stats["value_loss"],
                    "total_loss":   self.stats["total_loss"],
                    "entropy":      self.stats["policy_entropy"],
                    "value_mean":   self.stats["value_mean"],
                    "games":        self.stats["total_games"],
                    "samples":      self.stats["samples_collected"],
                    "lr":           round(scheduler.get_last_lr()[0], 6),
                }
                print(f"[Treinador] 🎯 Época {self.stats['epochs_completed']} | Jogos Concluídos: {self.stats['total_games']} | Amostras no Buffer: {self.stats['samples_collected']} | Total Loss: {self.stats['total_loss']:.4f} (Pol: {self.stats['policy_loss']:.4f}, Val: {self.stats['value_loss']:.4f})", flush=True)
                
                self.stats["history"].append(epoch_entry)
                if len(self.stats["history"]) > 200:
                    self.stats["history"].pop(0)

                sprt_interval = max(1, int(cfg.get("sprt_interval_epochs", 5)))
                if bool(cfg.get("league_daemon", False)) and (self.stats["epochs_completed"] % sprt_interval == 0):
                    try:
                        self.evaluate_and_gate_with_sprt(
                            self.model,
                            decks_pool=decks_pool,
                            max_pairs=int(cfg.get("sprt_max_pairs", 24)),
                        )
                    except Exception as e:
                        print(f"[SPRT] ⚠ Erro no gating periódico: {e}", flush=True)

                max_ep = cfg.get("max_epochs")
                if max_ep is not None and self.stats["epochs_completed"] >= int(max_ep):
                    print(f"[Treinador] 🏁 Meta de {max_ep} época(s) atingida. Finalizando loop...", flush=True)
                    self.is_running = False
                    break
            else:
                target_min = 32 if len(buffer) < 32 else min_train
                print(f"[Treinador] 📦 Buffer: {len(buffer)}/{target_min} amostras para otimização neural | Jogos: {self.stats['total_games']} | Acumulando dados...", flush=True)

            self.save_metrics()

            # ── 6. Salvar checkpoint periodicamente ─────────────────
            if games_since_save >= save_interval and (self.stats["epochs_completed"] > last_saved_epoch or newly_ingested > 0):
                games_since_save = 0
                last_saved_epoch = self.stats["epochs_completed"]
                self._save_checkpoint(self.model, buffer, epoch=last_saved_epoch, trainer_state=_build_trainer_state())

            if newly_ingested == 0 and headless_samples_ingested == 0:
                time.sleep(0.05)

        # Ao parar, garante que salva o estado final de forma síncrona
        if self.model is not None:
            self._save_checkpoint(self.model, buffer, async_save=False, epoch=self.stats.get("epochs_completed"), trainer_state=_build_trainer_state())
        self.save_metrics()

    # ── Helpers internos ──────────────────────────────────────────

    def _train_step(
        self,
        model: FaBPolicyValueNetwork,
        optimizer: torch.optim.Optimizer,
        scaler: Any,
        buffer,
        device: torch.device,
        batch_size: int,
        use_amp: bool,
        epoch_ratio: float = 0.0,
    ):
        model.train()
        eff_batch = min(batch_size, len(buffer))
        batch_out = buffer.sample_batch(
            batch_size=eff_batch,
            device=device,
            prioritized=True,
            epoch_ratio=epoch_ratio,
            return_is_weights=True,
            return_aux=True,
            return_indices=True,
        )
        if len(batch_out) == 6:
            states_b, policies_b, values_b, is_weights_b, aux_targets, batch_indices = batch_out
        else:
            states_b, policies_b, values_b, is_weights_b, aux_targets = batch_out
            batch_indices = None

        optimizer.zero_grad(set_to_none=True)

        autocast_ctx = torch.amp.autocast("cuda", enabled=use_amp) if hasattr(torch, "amp") and hasattr(torch.amp, "autocast") else torch.cuda.amp.autocast(enabled=use_amp)
        with autocast_ctx:
            has_ptr = aux_targets.get("has_pointer_data") if isinstance(aux_targets, dict) else None
            use_pointer = (
                has_ptr is not None
                and bool(has_ptr.any())
                and hasattr(model, "forward_pointer")
                and isinstance(aux_targets, dict)
                and "token_card_ids" in aux_targets
            )
            self.teacher_kl_weight = float(self.config.get("teacher_kl_weight", getattr(SETTINGS, "teacher_kl_weight", 0.25)))
            teacher_pol = aux_targets.get("teacher_policy") if isinstance(aux_targets, dict) else None

            if use_pointer:
                ptr_mask = has_ptr.bool().to(states_b.device)
                leg_mask = ~ptr_mask
                act_counts_p = aux_targets["act_counts"][ptr_mask]
                logits_k, ptr_value, ptr_aux = model.forward_pointer(
                    token_card_ids=aux_targets["token_card_ids"][ptr_mask],
                    token_zones=aux_targets["token_zones"][ptr_mask],
                    token_owners=aux_targets["token_owners"][ptr_mask],
                    token_scalars=aux_targets["token_scalars"][ptr_mask],
                    global_vec=states_b[ptr_mask, :64],
                    act_kinds=aux_targets["act_kinds"][ptr_mask],
                    act_token_idxs=aux_targets["act_token_idxs"][ptr_mask],
                    act_features=aux_targets["act_features"][ptr_mask],
                    act_counts=act_counts_p,
                    return_aux=True,
                )
                k_dim = logits_k.size(-1)
                ptr_log_probs = F.log_softmax(logits_k.float(), dim=-1)
                ptr_probs = ptr_log_probs.exp()
                arange_k = torch.arange(k_dim, device=logits_k.device).unsqueeze(0)
                valid_k_mask = arange_k < act_counts_p.to(device=logits_k.device, dtype=torch.long).view(-1, 1)

                target_p = policies_b[ptr_mask, :k_dim].float() * valid_k_mask.float()
                t_sum = target_p.sum(dim=-1, keepdim=True)
                has_target_p = (t_sum.squeeze(-1) > 1e-6).float()
                target_p = torch.where(t_sum > 1e-6, target_p / t_sum.clamp(min=1e-6), target_p)
                ptr_loss_policy = -(target_p * ptr_log_probs).sum(dim=-1) * has_target_p

                if teacher_pol is not None and self.teacher_kl_weight > 0:
                    t_ptr = teacher_pol[ptr_mask, :k_dim].float() * valid_k_mask.float()
                    tp_sum = t_ptr.sum(dim=-1, keepdim=True)
                    has_t_ptr = (tp_sum.squeeze(-1) > 1e-6).float()
                    t_ptr_norm = torch.where(tp_sum > 1e-6, t_ptr / tp_sum.clamp(min=1e-6), valid_k_mask.float())
                    kl_terms = ptr_probs * (ptr_log_probs.clamp(min=-1e4) - torch.log(t_ptr_norm.clamp(min=1e-6)))
                    kl_ptr = torch.where(valid_k_mask, kl_terms, torch.zeros_like(kl_terms)).sum(dim=-1).clamp(min=0.0) * has_t_ptr
                    ptr_loss_policy = ptr_loss_policy + self.teacher_kl_weight * kl_ptr

                ptr_entropy = -(ptr_probs.detach() * ptr_log_probs.detach() * valid_k_mask.float()).sum(dim=-1)

                if bool(leg_mask.any()):
                    leg_logits, leg_value, leg_aux = model(states_b[leg_mask], return_aux=True)
                    leg_log_probs = F.log_softmax(leg_logits.float(), dim=-1)
                    leg_probs = leg_log_probs.exp()
                    leg_loss_policy = -(policies_b[leg_mask].float() * leg_log_probs).sum(dim=-1)
                    leg_entropy = -(leg_probs.detach() * leg_log_probs.detach()).sum(dim=-1)

                    bsz = states_b.size(0)
                    out_dev = logits_k.device
                    ptr_mask_out = ptr_mask.to(out_dev)
                    leg_mask_out = leg_mask.to(out_dev)

                    sample_loss_policy = torch.zeros(bsz, device=out_dev, dtype=torch.float32)
                    sample_loss_policy[ptr_mask_out] = ptr_loss_policy
                    sample_loss_policy[leg_mask_out] = leg_loss_policy

                    value_preds = torch.zeros((bsz, 1), device=out_dev, dtype=torch.float32)
                    value_preds[ptr_mask_out] = ptr_value.view(-1, 1).float()
                    value_preds[leg_mask_out] = leg_value.view(-1, 1).float()

                    aux_preds = {
                        "delta_hp": torch.zeros((bsz, 1), device=out_dev, dtype=torch.float32),
                        "turn_dmg": torch.zeros((bsz, 1), device=out_dev, dtype=torch.float32),
                    }
                    aux_preds["delta_hp"][ptr_mask_out] = ptr_aux["delta_hp"].view(-1, 1).float()
                    aux_preds["delta_hp"][leg_mask_out] = leg_aux["delta_hp"].view(-1, 1).float()
                    aux_preds["turn_dmg"][ptr_mask_out] = ptr_aux["turn_dmg"].view(-1, 1).float()
                    aux_preds["turn_dmg"][leg_mask_out] = leg_aux["turn_dmg"].view(-1, 1).float()

                    sample_entropy = torch.zeros(bsz, device=out_dev, dtype=torch.float32)
                    sample_entropy[ptr_mask_out] = ptr_entropy
                    sample_entropy[leg_mask_out] = leg_entropy
                else:
                    sample_loss_policy = ptr_loss_policy
                    value_preds = ptr_value.float()
                    aux_preds = {k: v.float() for k, v in ptr_aux.items()}
                    sample_entropy = ptr_entropy
            else:
                policy_logits, value_preds, aux_preds = model(states_b, return_aux=True)

                log_probs  = F.log_softmax(policy_logits.float(), dim=-1)
                probs      = log_probs.exp()
                # Perdas individuais por amostra
                sample_loss_policy = -(policies_b.float() * log_probs).sum(dim=-1)
                if teacher_pol is not None and self.teacher_kl_weight > 0 and teacher_pol.shape == probs.shape:
                    t_leg = teacher_pol.float()
                    valid_t = (t_leg.sum(dim=-1) > 1e-6).float()
                    kl_teacher = (probs * (log_probs - torch.log(t_leg.clamp(min=1e-6)))).sum(dim=-1).clamp(min=0.0) * valid_t
                    sample_loss_policy = sample_loss_policy + self.teacher_kl_weight * kl_teacher
                sample_entropy = -(probs.detach() * log_probs.detach()).sum(dim=-1)

            use_huber = bool(self.config.get("use_huber_loss", True))
            if use_huber:
                sample_loss_value = F.smooth_l1_loss(value_preds.float().squeeze(-1), values_b.float().squeeze(-1), reduction="none", beta=1.0)
            else:
                sample_loss_value = (value_preds.float().squeeze(-1) - values_b.float().squeeze(-1)) ** 2

            # Ponderação por Importance Sampling (Schaul et al. 2016)
            loss_policy = (is_weights_b.float() * sample_loss_policy).mean()
            loss_value  = (is_weights_b.float() * sample_loss_value).mean()

            # Alvos Auxiliares KataGo (David J. Wu, 2019)
            loss_aux_delta = F.mse_loss(aux_preds["delta_hp"].float().squeeze(-1), aux_targets["delta_hp"].float().squeeze(-1))
            loss_aux_dmg   = F.mse_loss(aux_preds["turn_dmg"].float().squeeze(-1), aux_targets["turn_dmg"].float().squeeze(-1))
            aux_loss = 0.2 * (loss_aux_delta + loss_aux_dmg)

            val_weight = float(self.config.get("value_loss_weight", 0.5))
            total_loss = loss_policy + (val_weight * loss_value) + aux_loss

        scaler.scale(total_loss).backward()
        scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(model.parameters(), SETTINGS.grad_clip_norm)
        scaler.step(optimizer)
        scaler.update()

        with torch.no_grad():
            raw_entropy = sample_entropy.detach().mean() / float(np.log(2))
            raw_val_mean = value_preds.detach().mean()
            metrics_gpu = torch.stack([loss_policy, loss_value, total_loss, raw_entropy, raw_val_mean]).detach()
            if batch_indices is not None and hasattr(buffer, "update_priorities"):
                val_err_gpu = torch.abs(value_preds.squeeze(-1) - values_b.squeeze(-1)).detach() + 0.5 * sample_loss_policy.detach().clamp(max=4.0)
                combined_cpu = torch.cat([metrics_gpu, val_err_gpu.flatten()]).cpu().numpy()
                m_list = combined_cpu[:5].tolist()
                buffer.update_priorities(batch_indices, combined_cpu[5:])
            else:
                m_list = metrics_gpu.cpu().tolist()

        def _safe_float(v: Any, default: float = 0.0) -> float:
            try:
                val = float(v)
                return default if (math.isnan(val) or math.isinf(val)) else val
            except Exception:
                return default

        return tuple(_safe_float(x) for x in m_list)

    def _compute_curriculum_weights(self, pool: List[str]) -> Optional[Dict[str, float]]:
        if not bool(self.config.get("curriculum", False)) or not pool:
            return None
        try:
            from stats_manager import get_stats_data, get_hero_training_recommendations, canonicalize_deck_name
            deck_stats = (get_stats_data() or {}).get("deck_stats", {})
            recs = get_hero_training_recommendations(deck_stats)
            bottlenecks = {r.get("deck") for r in recs.get("bottlenecks", [])}
            under_sampled = {r.get("deck") for r in recs.get("under_sampled", [])}
            weights: Dict[str, float] = {}
            for slug in pool:
                canon = canonicalize_deck_name(slug)
                info = deck_stats.get(canon) or deck_stats.get(slug) or {}
                matches = int(info.get("matches", 0))
                wins = int(info.get("wins", 0))
                wr = (wins / matches * 100.0) if matches > 0 else 50.0
                w = 1.0
                if (matches >= 3 and wr < 45.0) or canon in bottlenecks:
                    w += 1.0
                if matches < 6 or canon in under_sampled:
                    w += 0.75
                if matches >= 10 and wr > 65.0:
                    w = max(0.25, w * 0.5)
                weights[slug] = max(0.25, round(w, 3))
            return weights
        except Exception:
            return None

    def _next_deck_pair(self, pool: List[str]):
        matchup_mode = str(self.config.get("matchup_mode", "cross")).lower()
        deck_weights = self._compute_curriculum_weights(pool)
        d1, d2 = self.matchup_engine.next_pair(pool, mode=matchup_mode, deck_weights=deck_weights)
        self.deck_rot_idx += 1
        return d1, d2

    def _sample_league_opponent(self, cfg: Dict[str, Any]) -> Optional[FaBPolicyValueNetwork]:
        """
        Self-Play League: Amostra um checkpoint histórico como oponente (AlphaStar/KataGo style)
        para mitigar esquecimento catastrófico e drift de política.
        """
        if not bool(cfg.get("league_play", False)):
            return None

        league_prob = float(cfg.get("league_prob", 0.25))
        if random.random() > league_prob:
            return None

        ckpt_dir = str(cfg.get("checkpoint_dir") or SETTINGS.checkpoint_dir)
        if not os.path.exists(ckpt_dir):
            return None

        ckpts = [
            os.path.join(ckpt_dir, f)
            for f in os.listdir(ckpt_dir)
            if f.endswith(".pt") and f != "trainer_state.pt"
        ]
        if not ckpts:
            return None

        chosen_ckpt = random.choice(ckpts)
        try:
            target_dev = str(cfg.get("device") or "cpu")
            opp_net, _ = create_model(checkpoint_path=chosen_ckpt, device=target_dev)
            opp_net.eval()
            return opp_net
        except Exception:
            return None

    @staticmethod
    def _get_all_decks() -> List[str]:
        try:
            from deck_manager.repository import list_saved_decks, list_cc_legal_decks
            if str(getattr(SETTINGS, "active_format", "cc")).lower() == "cc":
                decks = list_cc_legal_decks() or list_saved_decks()
            else:
                decks = list_saved_decks()
            return [d["slug"] for d in decks]
        except Exception:
            return []

    def evaluate_and_gate_with_sprt(
        self,
        challenger_model: FaBPolicyValueNetwork,
        decks_pool: Optional[List[str]] = None,
        max_pairs: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Avalia challenger_model contra SETTINGS.teacher_checkpoint via SPRT pareado espelhado.
        Promove o candidato (salvando atomicamente + reduzindo teacher_kl_weight) quando aprovado,
        ou faz rollback para SETTINGS.teacher_checkpoint quando rejeitado.
        """
        device_str = str(self.config.get("device", "cpu"))
        ckpt_path = str(SETTINGS.teacher_checkpoint) if os.path.exists(str(SETTINGS.teacher_checkpoint)) else None
        baseline_model, _ = create_model(checkpoint_path=ckpt_path, device=device_str)
        baseline_model.eval()

        pool = decks_pool or self._get_all_decks()
        mcts_sims = int(self.config.get("mcts_sims", 8))
        eff_max_pairs = int(max_pairs if max_pairs is not None else self.config.get("sprt_max_pairs", 24))

        sprt_fn = run_paired_sprt_benchmark
        if sprt_fn is _ORIG_RUN_PAIRED_SPRT and _benchmark_sprt.run_paired_sprt_benchmark is not _ORIG_RUN_PAIRED_SPRT:
            sprt_fn = _benchmark_sprt.run_paired_sprt_benchmark

        res = sprt_fn(
            challenger_model=challenger_model,
            baseline_model=baseline_model,
            decks_pool=pool,
            max_pairs=eff_max_pairs,
            mcts_sims=mcts_sims,
            device=device_str,
            p0=float(getattr(SETTINGS, "sprt_p0", 0.50)),
            p1=float(getattr(SETTINGS, "sprt_p1", 0.55)),
            alpha=float(getattr(SETTINGS, "sprt_alpha", 0.05)),
            beta=float(getattr(SETTINGS, "sprt_beta", 0.05)),
        )
        promoted = bool(
            res.get("status") == "accept"
            or (int(res.get("games_played", 0)) >= 40 and float(res.get("winrate", 0.0)) >= 0.55)
        )
        res["promoted"] = promoted
        if promoted:
            cur_kl = float(getattr(self, "teacher_kl_weight", getattr(SETTINGS, "teacher_kl_weight", 0.25)))
            self.teacher_kl_weight = max(0.05, cur_kl * 0.85)
            if "teacher_kl_weight" in self._extra:
                self._extra["teacher_kl_weight"] = self.teacher_kl_weight
            state_cpu = {
                k: (v.detach().cpu().clone() if torch.is_tensor(v) else v)
                for k, v in challenger_model.state_dict().items()
            }
            atomic_torch_save(state_cpu, str(SETTINGS.teacher_checkpoint))
            ep = int(self.stats.get("epochs_completed", 0))
            gen_path = os.path.join(str(SETTINGS.checkpoint_dir), f"gen_{ep:04d}.pt")
            atomic_torch_save(state_cpu, gen_path)
            print(f"[SPRT] ✅ Candidato PROMOVIDO (WR={res.get('winrate', 0.0):.2%}, jogos={res.get('games_played', 0)}) -> {gen_path}", flush=True)
        elif res.get("status") == "reject" and ckpt_path is not None and self.model is not None:
            self.model.load_state_dict(baseline_model.state_dict())
            print(f"[SPRT] ⏪ Candidato REJEITADO (WR={res.get('winrate', 0.0):.2%}) — rollback para {ckpt_path}", flush=True)
        return res

    def _update_elo(self, room_id: str, d1_slug: str, d2_slug: str):
        logs_dir = get_logs_dir()
        m1_path = os.path.join(BASE_DIR, logs_dir, f"{room_id}_Bot1.json")
        m2_path = os.path.join(BASE_DIR, logs_dir, f"{room_id}_Bot2.json")
        if not (os.path.exists(m1_path) and os.path.exists(m2_path)):
            return
        try:
            with open(m1_path) as f1:
                m1 = json.load(f1).get("metrics", {})
            with open(m2_path) as f2:
                m2 = json.load(f2).get("metrics", {})
            h1 = m1.get("health", 40)
            h2 = m2.get("health", 40)
            from stats_manager import update_match_result
            if h1 <= 0 or h2 <= 0:
                w_id = 1 if h2 <= 0 else 2
                turn = max(m1.get("turn", 15), m2.get("turn", 15))
                update_match_result(
                    room_id, d1_slug, d2_slug,
                    h1, h2, turn, w_id
                )
            elif h1 > 0 and h2 > 0:
                turn = max(m1.get("turn", 0), m2.get("turn", 0))
                if turn >= 2:
                    update_match_result(
                        room_id, d1_slug, d2_slug,
                        h1, h2, turn, 0,
                        is_invalid_match=True,
                        invalid_reason="Tempo Esgotado / Timeout" if self.is_running else "Interrompida pelo Usuário"
                    )
        except Exception:
            pass

    @classmethod
    def _save_checkpoint(
        cls,
        model: FaBPolicyValueNetwork,
        buffer,
        async_save: bool = True,
        epoch: Optional[int] = None,
        trainer_state: Optional[Dict[str, Any]] = None,
    ):
        ckpt_dir = str(SETTINGS.checkpoint_dir)
        os.makedirs(ckpt_dir, exist_ok=True)
        state_dict_cpu = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        trainer_state_copy = dict(trainer_state) if isinstance(trainer_state, dict) else None

        def _do_save():
            try:
                atomic_torch_save(state_dict_cpu, str(SETTINGS.teacher_checkpoint))
                if epoch is not None:
                    gen_path = os.path.join(ckpt_dir, f"gen_{int(epoch):04d}.pt")
                    atomic_torch_save(state_dict_cpu, gen_path)
                    gens = sorted(
                        f for f in os.listdir(ckpt_dir)
                        if f.startswith("gen_") and f.endswith(".pt")
                    )
                    for old_gen in gens[:-5]:
                        try:
                            os.remove(os.path.join(ckpt_dir, old_gen))
                        except OSError:
                            pass
                if trainer_state_copy is not None:
                    atomic_torch_save(trainer_state_copy, os.path.join(ckpt_dir, "trainer_state.pt"))
                if buffer is not None and hasattr(buffer, "save"):
                    buffer.save()
                print(f"[Treinador] 💾 Checkpoint salvo: {SETTINGS.teacher_checkpoint}", flush=True)
            except Exception as e:
                print(f"[Treinador] ⚠ Erro ao salvar checkpoint: {e}", flush=True)

        if async_save:
            t = threading.Thread(target=_do_save, daemon=True)
            t.start()
        else:
            _do_save()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="GPUTrainingOrchestrator")
    parser.add_argument("--headless", action="store_true", help="Run headless in-memory self-play loop bypassing Talishar API")
    parser.add_argument("--max-epochs", type=int, default=None, help="Maximum absolute epochs completed before stopping")
    parser.add_argument("--epochs", type=int, default=None, help="Number of new epochs to train from now before stopping")
    parser.add_argument("--timeout", type=int, default=None, help="Maximum execution time in seconds before stopping")
    parser.add_argument("--workers", type=int, default=None, help="Number of parallel matches / workers")
    parser.add_argument("--batch-size", type=int, default=None, help="Batch size for neural network training")
    parser.add_argument("--mcts-sims", type=int, default=None, help="Number of MCTS simulations per decision")
    parser.add_argument("--device", type=str, default=None, help="Trainer device (e.g. cuda:0 or cpu)")
    parser.add_argument("--bot-device", type=str, default=None, help="Inference device for bots (cuda:0, cpu, or auto)")
    parser.add_argument("--train-steps", type=int, default=None, help="Number of gradient optimization steps per epoch (default: 1)")
    parser.add_argument("--max-resources", action="store_true", help="Enable maximum hardware utilization mode")
    parser.add_argument("--batched-inference", action="store_true", help="Enable dynamic batching of MCTS neural evaluations across concurrent workers")
    parser.add_argument("--use-ismcts", action="store_true", help="Use Single-Tree IS-MCTS (depth-2 opponent lookahead) during headless self-play")
    parser.add_argument("--league-play", action="store_true", help="Enable Self-Play League against historical checkpoints")
    parser.add_argument("--league-daemon", action="store_true", help="Enable periodic SPRT gating and automatic champion promotion/rollback")
    parser.add_argument("--sprt-max-pairs", type=int, default=24, help="Maximum mirrored pairs per SPRT gate (default: 24)")
    parser.add_argument("--sprt-interval-epochs", type=int, default=5, help="Epochs between SPRT gating checks when --league-daemon is enabled (default: 5)")
    parser.add_argument("--curriculum", action="store_true", help="Weight matchup sampling toward low-winrate and under-sampled decks")
    parser.add_argument("--decks", type=str, default=None, help="Lista de decks separados por vírgula (ex: jarl,levia,cindra)")
    parser.add_argument("--matchup-mode", type=str, choices=["cross", "mirror", "mixed", "focus"], default="cross", help="Modo de pareamento: cross (todos contra todos), mirror (apenas espelhados), mixed ou focus (deck[0] vs todos)")
    args = parser.parse_args()

    if args.max_resources:
        os.environ["FAB_MAX_RESOURCES"] = "1"
    if args.workers is not None:
        os.environ["FAB_WORKERS"] = str(args.workers)
    if args.batch_size is not None:
        os.environ["FAB_BATCH_SIZE"] = str(args.batch_size)
    if args.mcts_sims is not None:
        os.environ["FAB_MCTS_SIMS"] = str(args.mcts_sims)

    from config.settings import refresh_settings
    SETTINGS = refresh_settings()
    
    # Hardware Pre-flight Check
    # (Usamos vram_gb * 1024 para obter vram_mb)
    vram_mb = SETTINGS.vram_gb * 1024
    sm_count = SETTINGS.sm_count
    
    sims = args.mcts_sims or SETTINGS.mcts_simulations
    workers = args.workers or SETTINGS.num_workers
    footprint_mb = sims * workers * 1.5
    
    print(f"[Pre-flight] Detalhes GPU: {vram_mb:.0f}MB VRAM | {sm_count} SMs", flush=True)
    print(f"[Pre-flight] Footprint estimado: {footprint_mb:.0f}MB VRAM (Workers: {workers}, MCTS Sims: {sims})", flush=True)
    
    if footprint_mb > vram_mb:
        print("[Pre-flight] 🚨 AVISO: Footprint estimado excede a VRAM disponível. Abortando treinamento para evitar OOM.", flush=True)
        sys.exit(1)
    
    print("[Pre-flight] Hardware Check aprovado. Iniciando Orquestrador...", flush=True)
    if args.batched_inference and not args.headless:
        print("[Pre-flight] ℹ️ Dica: '--batched-inference' acelera o treinamento em memória GPU via '--headless'. Em Sim2Real, as partidas rodam via subprocessos no Talishar.", flush=True)
    
    custom_cfg = {
        "headless": args.headless,
        "batched_inference": args.batched_inference,
        "use_ismcts": args.use_ismcts,
        "league_play": args.league_play,
        "league_daemon": args.league_daemon,
        "sprt_max_pairs": args.sprt_max_pairs,
        "sprt_interval_epochs": args.sprt_interval_epochs,
        "curriculum": args.curriculum,
    }
    if args.max_epochs is not None:
        custom_cfg["max_epochs"] = args.max_epochs
    if args.workers is not None:
        custom_cfg["num_workers"] = args.workers
    if args.batch_size is not None:
        custom_cfg["batch_size"] = args.batch_size
    if args.mcts_sims is not None:
        custom_cfg["mcts_sims"] = args.mcts_sims
    if args.device is not None:
        custom_cfg["device"] = args.device
    if args.bot_device is not None:
        custom_cfg["bot_device"] = args.bot_device
    if args.train_steps is not None:
        custom_cfg["train_steps"] = args.train_steps
    if args.matchup_mode is not None:
        custom_cfg["matchup_mode"] = args.matchup_mode
    if args.decks is not None:
        raw_slugs = [d.strip() for d in args.decks.split(",") if d.strip()]
        cleaned_slugs = [s.replace(".json", "").replace("decks/", "") for s in raw_slugs]
        custom_cfg["training_decks"] = cleaned_slugs

    orchestrator = GPUTrainingOrchestrator()
    if args.epochs is not None:
        target_epochs = orchestrator.stats.get("epochs_completed", 0) + args.epochs
        custom_cfg["max_epochs"] = target_epochs

    orchestrator.start(custom_config=custom_cfg)
    start_time = time.time()
    
    try:
        while orchestrator.is_running:
            if args.timeout is not None and (time.time() - start_time) >= args.timeout:
                print(f"[Treinador] ⏱ Timeout de {args.timeout}s atingido. Encerrando orquestrador...", flush=True)
                orchestrator.stop()
                break
            time.sleep(1)
    except KeyboardInterrupt:
        orchestrator.stop()
        print("Treinamento finalizado.", flush=True)
