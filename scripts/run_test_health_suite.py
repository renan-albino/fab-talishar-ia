#!/usr/bin/env python3
"""
scripts/run_test_health_suite.py
================================
Executor em estágios com monitoramento periódico, logging estruturado e
verificação estrita de higiene/zero vazamentos para toda a suíte FaB Talishar AI.

Uso:
  ./venv/bin/python scripts/run_test_health_suite.py
  ./venv/bin/python scripts/run_test_health_suite.py --heartbeat 3 --repeat 2 --interval 5
  ./venv/bin/python scripts/run_test_health_suite.py --quick --json
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

PYTHON_BIN = os.path.join(ROOT_DIR, "venv", "bin", "python")
if not os.path.exists(PYTHON_BIN):
    PYTHON_BIN = sys.executable

HEALTH_LOGS_DIR = os.path.join(ROOT_DIR, "logs", "test_health")

_PROD_DATA_WATCH = (
    os.path.join("data", "talishar_stats.db"),
    os.path.join("data", "tournament_results.json"),
    os.path.join("data", "equipment_usage_stats.json"),
    os.path.join("data", "turn_order_stats.json"),
    os.path.join("data", ".human_assimilation.json"),
    os.path.join("data", "training_metrics.json"),
    os.path.join("data", "training_stats.json"),
    os.path.join("data", "replay_buffer.npz"),
    os.path.join("data", "model_latest.pt"),
)


def _read_rss_mb(pid: int) -> float:
    status_path = f"/proc/{pid}/status"
    try:
        with open(status_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    parts = line.split()
                    if len(parts) >= 2:
                        return round(int(parts[1]) / 1024.0, 1)
    except OSError:
        pass
    return 0.0


def _snapshot_tree_files(rel_dir: str, ignore_prefixes: Tuple[str, ...] = ()) -> Dict[str, Tuple[int, int]]:
    base = Path(ROOT_DIR) / rel_dir
    snap: Dict[str, Tuple[int, int]] = {}
    if not base.exists():
        return snap
    for p in base.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT_DIR).as_posix()
        if any(rel.startswith(pref) for pref in ignore_prefixes):
            continue
        st = p.stat()
        snap[rel] = (st.st_size, st.st_mtime_ns)
    return snap


def _snapshot_watched_data() -> Dict[str, Optional[Tuple[int, int]]]:
    out: Dict[str, Optional[Tuple[int, int]]] = {}
    for rel in _PROD_DATA_WATCH:
        p = Path(ROOT_DIR) / rel
        if p.exists():
            st = p.stat()
            out[rel] = (st.st_size, st.st_mtime_ns)
        else:
            out[rel] = None
    data_dir = Path(ROOT_DIR) / "data"
    if data_dir.exists():
        for p in data_dir.iterdir():
            if p.is_file() and (p.name.endswith(".tmp.npz") or (p.name.startswith("test_") and p.name.endswith(".lock"))):
                st = p.stat()
                rel = p.relative_to(ROOT_DIR).as_posix()
                out[rel] = (st.st_size, st.st_mtime_ns)
    return out


def check_preflight_cleanliness() -> Tuple[bool, Dict[str, Any]]:
    from deck_manager.repository import list_cc_legal_decks

    issues: List[str] = []

    ckpt_dir = Path(ROOT_DIR) / "data" / "checkpoints"
    if ckpt_dir.exists():
        for p in ckpt_dir.iterdir():
            if not p.is_file():
                continue
            if p.name.startswith("teacher_epoch_") or p.name.endswith(".corrupted.bak") or p.name.endswith(".pt"):
                issues.append(f"Checkpoint residual em data/checkpoints/: {p.name}")

    data_dir = Path(ROOT_DIR) / "data"
    if data_dir.exists():
        for p in data_dir.iterdir():
            if p.is_file() and (p.name.endswith(".tmp.npz") or (p.name.startswith("test_") and p.name.endswith(".lock"))):
                issues.append(f"Arquivo temporario residual em data/: {p.name}")

    logs_dir = Path(ROOT_DIR) / "logs"
    if logs_dir.exists():
        for p in logs_dir.iterdir():
            if p.name == "test_health":
                continue
            if p.is_file() and (p.name.startswith("test_") or p.name.startswith("Human_vs_Bot_") or p.name.endswith(".jsonl")):
                issues.append(f"Log residual em logs/: {p.name}")

    exc_dir = logs_dir / "exceptions"
    if exc_dir.exists():
        for p in exc_dir.iterdir():
            if p.is_file():
                issues.append(f"Dump de excecao residual em logs/exceptions/: {p.name}")

    cc_decks = [d["slug"] for d in list_cc_legal_decks() if isinstance(d, dict) and d.get("slug")]
    if not cc_decks:
        issues.append("Nenhum deck legal em CC encontrado em decks/")

    baseline = {
        "logs": _snapshot_tree_files("logs", ignore_prefixes=("logs/test_health/",)),
        "checkpoints": _snapshot_tree_files("data/checkpoints"),
        "data_watch": _snapshot_watched_data(),
    }
    return len(issues) == 0, {"issues": issues, "cc_decks": cc_decks, "baseline": baseline}


def check_postflight_zero_leaks(baseline: Dict[str, Any]) -> Tuple[bool, List[str]]:
    leaks: List[str] = []

    cur_logs = _snapshot_tree_files("logs", ignore_prefixes=("logs/test_health/",))
    base_logs = baseline["logs"]
    for rel, meta in cur_logs.items():
        if rel not in base_logs:
            leaks.append(f"Novo arquivo vazado em logs/: {rel}")
        elif rel != "logs/dashboard.log" and meta != base_logs[rel]:
            leaks.append(f"Arquivo alterado em logs/: {rel}")

    cur_ckpts = _snapshot_tree_files("data/checkpoints")
    for rel in cur_ckpts:
        if rel not in baseline["checkpoints"]:
            leaks.append(f"Checkpoint vazado em data/checkpoints/: {rel}")

    cur_data = _snapshot_watched_data()
    for rel, meta in cur_data.items():
        if meta != baseline["data_watch"].get(rel):
            leaks.append(f"Estado de producao alterado em {rel}")

    return len(leaks) == 0, leaks


def run_monitored_stage(
    name: str,
    cmd: List[str],
    env: Dict[str, str],
    log_fp,
    logger,
    heartbeat_sec: float = 4.0,
    stage_timeout: float = 180.0,
    stall_timeout: float = 120.0,
) -> Dict[str, Any]:
    start = time.monotonic()
    last_out = start
    last_hb = start
    peak_rss = 0.0
    lines_logged = 0
    tail: List[str] = []
    timed_out = False
    stalled = False

    msg_start = f"=== [STAGE START] {name}: {' '.join(cmd)} ==="
    logger.info(msg_start)
    log_fp.write(f"\n{msg_start}\n")
    log_fp.flush()

    proc = subprocess.Popen(
        cmd,
        cwd=ROOT_DIR,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )

    state_lock = threading.Lock()

    def _reader():
        nonlocal last_out, lines_logged
        assert proc.stdout is not None
        for raw_line in proc.stdout:
            line = raw_line.rstrip("\r\n")
            with state_lock:
                last_out = time.monotonic()
                lines_logged += 1
                tail.append(line)
                if len(tail) > 25:
                    tail.pop(0)
            log_fp.write(f"[{name}] {line}\n")
        log_fp.flush()

    t = threading.Thread(target=_reader, daemon=True)
    t.start()

    while proc.poll() is None:
        now = time.monotonic()
        elapsed = now - start
        with state_lock:
            silent = now - last_out
            cur_lines = lines_logged
        rss = _read_rss_mb(proc.pid)
        if rss > peak_rss:
            peak_rss = rss

        if elapsed > stage_timeout:
            timed_out = True
            logger.error(f"[TIMEOUT] {name} excedeu {stage_timeout:.1f}s -> encerrando PID {proc.pid}")
            proc.terminate()
            break
        if stall_timeout > 0 and silent > stall_timeout:
            stalled = True
            logger.error(f"[STALL] {name} sem output ha {silent:.1f}s -> encerrando PID {proc.pid}")
            proc.terminate()
            break

        if (now - last_hb) >= heartbeat_sec:
            last_hb = now
            hb_line = (
                f"[HEARTBEAT] stage={name} elapsed={elapsed:.1f}s "
                f"silent={silent:.1f}s rss_mb={rss:.1f} lines={cur_lines}"
            )
            logger.info(hb_line)
            print(hb_line, flush=True)
            log_fp.flush()

        time.sleep(min(0.25, max(0.05, heartbeat_sec / 4.0)))

    try:
        rc = proc.wait(timeout=5.0)
    except subprocess.TimeoutExpired:
        proc.kill()
        rc = proc.wait()
    t.join(timeout=2.0)

    duration = round(time.monotonic() - start, 2)
    ok = (rc == 0) and not timed_out and not stalled
    status = "PASS" if ok else ("TIMEOUT" if timed_out else ("STALL" if stalled else "FAIL"))
    end_line = (
        f"=== [STAGE END] {name} status={status} rc={rc} "
        f"duration={duration:.2f}s peak_rss_mb={peak_rss:.1f} lines={lines_logged} ==="
    )
    logger.info(end_line)
    log_fp.write(end_line + "\n")
    log_fp.flush()

    return {
        "name": name,
        "status": status,
        "ok": ok,
        "returncode": int(rc),
        "duration_s": duration,
        "peak_rss_mb": peak_rss,
        "lines_logged": lines_logged,
        "tail": tail[-12:],
    }


def _run_internal_probe() -> int:
    """Executa sonda E2E isolada cobrindo 5 fases, Single-Tree IS-MCTS, Resampling, Coaching e Pointer _train_step."""
    import numpy as np
    import torch

    from ai.blunder_reviewer import generate_tactical_coaching_report
    from ai.env.decision import build_decision
    from ai.experience_collector import ReplayBuffer
    from ai.mcts.ismcts import ISMCTSEngine
    from ai.mcts.world_generator import resample_from_infostate
    from ai.model import FaBCardTransformerNetwork
    from ai.training.headless_env import HeadlessSelfPlayLoop
    from ai.training.orchestrator import GPUTrainingOrchestrator
    from deck_manager.repository import list_cc_legal_decks

    model = FaBCardTransformerNetwork()
    model.eval()

    # 1. 5 fases no build_decision + Pointer evaluate_decision + MC-Dropout
    phase_states = {
        "M": {
            "turnPhase": "M", "playerAP": 1, "playerHealth": 38, "opponentHealth": 36,
            "playerHero": "jarl_vetreidi", "opponentHero": "ser_boltyn_breaker_of_dawn",
            "playerHand": [{"cardNumber": "pummel_red", "name": "pummel_red", "cost": 0, "power": 4, "defense": 3, "pitch": 1}],
        },
        "B": {
            "turnPhase": "B", "playerHealth": 38, "opponentHealth": 36,
            "playerHand": [{"cardNumber": "sink_below_red", "name": "sink_below_red", "cost": 0, "power": 0, "defense": 4, "pitch": 1}],
            "activeChainLink": {"totalPower": 5, "attackCard": "command_and_conquer_red"},
        },
        "P": {
            "turnPhase": "P", "playerHealth": 38, "opponentHealth": 36,
            "playerHand": [{"cardNumber": "teklo_core_blue", "name": "teklo_core_blue", "cost": 0, "power": 0, "defense": 2, "pitch": 3}],
        },
        "D": {
            "turnPhase": "D", "playerHealth": 38, "opponentHealth": 36,
            "playerHand": [{"cardNumber": "razor_reflex_red", "name": "razor_reflex_red", "cost": 1, "power": 3, "defense": 2, "pitch": 1}],
        },
        "ARS": {
            "turnPhase": "ARS", "playerHealth": 38, "opponentHealth": 36,
            "playerHand": [{"cardNumber": "fate_foreseen_red", "name": "fate_foreseen_red", "cost": 0, "power": 0, "defense": 4, "pitch": 1}],
        },
    }
    phase_cands = {
        "M": [{"type": "hand", "slot_idx": 0, "name": "pummel_red", "mode": 27, "power": 4, "cost": 0, "pitch": 1, "score": 6.0}],
        "B": [{"type": "defend", "slot_idx": 0, "name": "sink_below_red", "mode": 27, "defense": 4, "score": 5.0}, {"type": "pass_block", "name": "pass_block", "mode": 99, "score": 0.1}],
        "P": [{"type": "pitch", "slot_idx": 0, "name": "teklo_core_blue", "mode": 27, "pitch": 3, "score": 4.0}],
        "D": [{"type": "reaction", "slot_idx": 0, "name": "razor_reflex_red", "mode": 27, "power": 3, "score": 4.5}],
        "ARS": [{"type": "arsenal", "slot_idx": 0, "name": "fate_foreseen_red", "mode": 4, "defense": 4, "score": 3.0}],
    }
    for ph, st in phase_states.items():
        dec = build_decision(st, candidates=phase_cands[ph], phase=ph, player_id=1)
        probs_k, val = model.evaluate_decision(dec, device="cpu")
        assert len(probs_k) == len(dec.legal_actions), f"Phase {ph} probs shape mismatch"
        assert np.isclose(float(probs_k.sum()), 1.0, atol=1e-4)
        assert -1.0 <= val <= 1.0
        mean_v, sigma = model.predict_value_with_uncertainty(dec.obs.flat_state_vec, num_samples=4, device="cpu")
        assert -1.0 <= mean_v <= 1.0 and sigma >= 0.0

    # 2. Single-Tree IS-MCTS + Resampling (<= 3 cópias) + Blunder Coaching
    engine = ISMCTSEngine(model=model, device="cpu")
    st_m = {
        **phase_states["M"],
        "opponentHandCount": 2,
        "opponentDiscard": [
            {"cardNumber": "sink_below_red", "defense": 4, "pitch": 1},
            {"cardNumber": "sink_below_red", "defense": 4, "pitch": 1},
            {"cardNumber": "sink_below_red", "defense": 4, "pitch": 1},
        ],
        "opponentPitch": [{"cardNumber": "blue_pitch_test", "pitch": 3, "power": 2, "defense": 3}],
        "opponentDeck": [{"cardNumber": "red_atk_test", "pitch": 1, "power": 6, "defense": 3}] * 3,
    }
    det_state = resample_from_infostate(st_m, rng=random.Random(7))
    seen_cards: Counter = Counter()
    for zkey in ("opponentHand", "opponentDiscard", "opponentPitch", "opponentDeck"):
        for entry in det_state.get(zkey, ()) or ():
            slug = str(entry.get("cardNumber", "") if hasattr(entry, "get") else entry).lower()
            if slug:
                seen_cards[slug] += 1
    assert seen_cards.get("sink_below_red", 0) <= 3, f"Violacao limite 3 copias: {seen_cards}"

    best_idx, pol, is_log = engine.search_single_tree_ismcts(
        st_m, legal_actions=phase_cands["M"], num_simulations=4, max_depth=2
    )
    assert 0 <= best_idx < len(phase_cands["M"]) + 1
    assert np.isclose(float(pol.sum()), 1.0, atol=1e-4)
    coaching = generate_tactical_coaching_report(
        [(st_m, pol, 1, 2.0), (st_m, pol, 1, -2.5)],
        ismcts_logs=[{"step_index": 0, "turn": 1, "phase": "M", **is_log}],
        bot_player_id=1,
    )
    assert len(coaching) >= 1 and coaching[0]["severity"] in ("BLUNDER", "INACCURACY")

    # 3. HeadlessSelfPlayLoop -> ReplayBuffer -> GPUTrainingOrchestrator._train_step -> v4 save/load
    cc_decks = [d["slug"] for d in list_cc_legal_decks() if isinstance(d, dict) and d.get("slug")]
    d1 = cc_decks[0] if cc_decks else "jarl"
    d2 = cc_decks[1] if len(cc_decks) > 1 else "boltyn"

    loop = HeadlessSelfPlayLoop(model=model, mcts_sims=1, device="cpu")
    traj, winner = loop.play_game(d1, d2, seed=42)
    assert len(traj) > 0, "HeadlessSelfPlayLoop retornou trajetoria vazia"
    assert hasattr(traj[0], "decision") and traj[0].decision is not None

    buf = ReplayBuffer(max_capacity=512)
    ingested = buf.ingest_from_memory([(traj, winner)])
    assert ingested > 0 and int(buf.has_pointer_data[:len(buf)].sum()) > 0

    model.train()
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3)
    scaler = torch.amp.GradScaler("cuda", enabled=False) if hasattr(torch, "amp") and hasattr(torch.amp, "GradScaler") else torch.cuda.amp.GradScaler(enabled=False)
    before = [p.detach().clone() for p in model.pointer_action_head.parameters()]

    GPUTrainingOrchestrator.reset_instance()
    orch = GPUTrainingOrchestrator()
    try:
        loss_tuple = orch._train_step(model, opt, scaler, buf, torch.device("cpu"), batch_size=min(16, len(buf)), use_amp=False)
    finally:
        GPUTrainingOrchestrator.reset_instance()

    assert all(np.isfinite(x) for x in loss_tuple), f"Metricas nao finitas: {loss_tuple}"
    assert any(not torch.equal(b, p.detach()) for b, p in zip(before, model.pointer_action_head.parameters())), "pointer_action_head nao foi atualizado!"

    with tempfile.TemporaryDirectory(prefix="fab_probe_buf_") as tmpd:
        npz_path = os.path.join(tmpd, "probe_v4.npz")
        buf.save(npz_path)
        reloaded = ReplayBuffer(max_capacity=512)
        assert reloaded.load(npz_path)
        assert len(reloaded) == len(buf)
        assert np.array_equal(reloaded.has_pointer_data[:len(buf)], buf.has_pointer_data[:len(buf)])

    print(
        json.dumps(
            {
                "probe_ok": True,
                "phases_checked": list(phase_states.keys()),
                "headless_steps": len(traj),
                "buffer_size": len(buf),
                "pointer_updated": True,
                "losses": [round(float(x), 5) for x in loss_tuple],
            },
            ensure_ascii=False,
        )
    )
    return 0


def _run_internal_sprt() -> int:
    """Executa paired SPRT rapido em CPU com 2 modelos FaBCardTransformerNetwork."""
    from ai.model import FaBCardTransformerNetwork
    from scripts.benchmark_sprt import run_paired_sprt_benchmark

    challenger = FaBCardTransformerNetwork()
    baseline = FaBCardTransformerNetwork()
    res = run_paired_sprt_benchmark(
        challenger_model=challenger,
        baseline_model=baseline,
        max_pairs=1,
        mcts_sims=1,
        device="cpu",
    )
    assert res["games_played"] == 2
    assert isinstance(res["llr"], float)
    print(json.dumps({"sprt": res}, ensure_ascii=False))
    return 0


def run_single_sweep(
    sweep_idx: int,
    total_sweeps: int,
    quick: bool,
    heartbeat: float,
    stage_timeout: float,
    stall_timeout: float,
    log_fp,
    logger,
) -> Tuple[bool, Dict[str, Any]]:
    preflight_ok, preflight_info = check_preflight_cleanliness()
    logger.info(
        f"[PREFLIGHT] sweep={sweep_idx}/{total_sweeps} ok={preflight_ok} "
        f"cc_decks={len(preflight_info['cc_decks'])} issues={preflight_info['issues']}"
    )
    if not preflight_ok:
        return False, {
            "sweep": sweep_idx,
            "preflight_ok": False,
            "preflight_issues": preflight_info["issues"],
            "stages": [],
            "postflight_ok": False,
            "leaks": [],
        }

    stage_results: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="fab_test_health_sandbox_") as sandbox_dir:
        sandbox_logs = os.path.join(sandbox_dir, "logs")
        sandbox_ckpts = os.path.join(sandbox_dir, "checkpoints")
        os.makedirs(sandbox_logs, exist_ok=True)
        os.makedirs(sandbox_ckpts, exist_ok=True)

        env = os.environ.copy()
        env.update(
            {
                "PYTHONUNBUFFERED": "1",
                "FAB_LOGS_DIR": sandbox_logs,
                "FAB_ISMCTS_LOG_FILE": os.path.join(sandbox_logs, "ismcts_decisions.jsonl"),
                "FAB_REPLAY_BUFFER_PATH": os.path.join(sandbox_dir, "replay_buffer.npz"),
                "FAB_CHECKPOINT_DIR": sandbox_ckpts,
                "FAB_STATS_DB_PATH": os.path.join(sandbox_dir, "stats.db"),
                "FAB_SIM2REAL_LOG_FILE": os.path.join(sandbox_logs, "sim2real_anomalies.jsonl"),
                "FAB_LOG_TO_FILE": "1",
            }
        )

        pytest_args = (
            [PYTHON_BIN, "-m", "pytest", "tests/test_consolidated_option_c.py", "tests/test_headless_env.py", "tests/test_orchestrator.py", "tests/test_human_assimilation.py", "-q", "--tb=short"]
            if quick
            else [PYTHON_BIN, "-m", "pytest", "-q", "--durations=10", "--tb=short"]
        )

        stages: List[Tuple[str, List[str]]] = [
            ("G1_G2_smoke_and_compile", [PYTHON_BIN, ".agents/skills/automated-tasks/scripts/run_smoke_tests.py"]),
            ("G3_G6_pytest_suite", pytest_args),
            ("G4_G7_option_c_e2e_probe", [PYTHON_BIN, __file__, "--internal-probe"]),
            ("G8_paired_sprt", [PYTHON_BIN, __file__, "--internal-sprt"]),
            ("G8_swiss_tournament_no_persist", [PYTHON_BIN, ".agents/skills/automated-tasks/scripts/run_headless_tournament.py", "--no-persist", "--max-decks", "2", "--sims", "1", "--rounds", "1", "--json"]),
            ("G8_benchmark_single_tree", [PYTHON_BIN, ".agents/skills/automated-tasks/scripts/benchmark_mcts.py", "--engine", "single_tree", "--iterations", "2", "--sims", "2", "--include-headless", "--headless-games", "1"]),
            ("G9_analyze_ismcts_dry_run", [PYTHON_BIN, "scripts/analyze_ismcts.py", "--dry-run"]),
            ("G9_diagnose_sim2real", [PYTHON_BIN, ".agents/skills/automated-tasks/scripts/diagnose_sim2real.py", "--json"]),
            ("G9_healthcheck_ecosystem", [PYTHON_BIN, ".agents/skills/automated-tasks/scripts/healthcheck_talishar.py", "--json", "--timeout", "0.2"]),
        ]

        for st_name, cmd in stages:
            res = run_monitored_stage(
                name=st_name,
                cmd=cmd,
                env=env,
                log_fp=log_fp,
                logger=logger,
                heartbeat_sec=heartbeat,
                stage_timeout=stage_timeout,
                stall_timeout=stall_timeout,
            )
            stage_results.append(res)

    postflight_ok, leaks = check_postflight_zero_leaks(preflight_info["baseline"])
    logger.info(f"[POSTFLIGHT] sweep={sweep_idx}/{total_sweeps} ok={postflight_ok} leaks={leaks}")

    all_stages_ok = all(s["ok"] for s in stage_results)
    sweep_ok = preflight_ok and all_stages_ok and postflight_ok
    return sweep_ok, {
        "sweep": sweep_idx,
        "preflight_ok": preflight_ok,
        "preflight_issues": preflight_info["issues"],
        "cc_decks": preflight_info["cc_decks"],
        "stages": stage_results,
        "postflight_ok": postflight_ok,
        "leaks": leaks,
        "ok": sweep_ok,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Executor periódico e monitorado de saúde dos testes")
    parser.add_argument("--heartbeat", type=float, default=4.0, help="Intervalo de heartbeat em segundos (padrão: 4.0).")
    parser.add_argument("--stage-timeout", type=float, default=180.0, help="Timeout por estágio em segundos (padrão: 180.0).")
    parser.add_argument("--stall-timeout", type=float, default=120.0, help="Timeout de silêncio sem output (padrão: 120.0).")
    parser.add_argument("--repeat", type=int, default=1, help="Número de ciclos periódicos a executar (padrão: 1).")
    parser.add_argument("--interval", type=float, default=5.0, help="Pausa em segundos entre ciclos quando --repeat > 1.")
    parser.add_argument("--quick", action="store_true", help="Roda subconjunto pytest focado em vez da suíte completa.")
    parser.add_argument("--json", action="store_true", dest="output_json", help="Imprime o relatório final em JSON.")
    parser.add_argument("--internal-probe", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--internal-sprt", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()

    if args.internal_probe:
        return _run_internal_probe()
    if args.internal_sprt:
        return _run_internal_sprt()

    from ai.logger import configure_file_logging, get_logger

    os.makedirs(HEALTH_LOGS_DIR, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    log_path = os.path.join(HEALTH_LOGS_DIR, f"health_{ts}.log")
    stages_log_path = os.path.join(HEALTH_LOGS_DIR, f"stages_{ts}.log")
    report_path = os.path.join(HEALTH_LOGS_DIR, "latest_report.json")

    configure_file_logging(log_path)
    logger = get_logger("test_health")
    logger.info(
        f"Iniciando Test Health Suite (repeat={args.repeat}, quick={args.quick}, "
        f"health_log={log_path}, stages_log={stages_log_path})"
    )

    sweeps: List[Dict[str, Any]] = []
    overall_ok = True

    with open(stages_log_path, "w", encoding="utf-8") as log_fp:
        for idx in range(1, max(1, args.repeat) + 1):
            ok, sweep_summary = run_single_sweep(
                sweep_idx=idx,
                total_sweeps=max(1, args.repeat),
                quick=args.quick,
                heartbeat=args.heartbeat,
                stage_timeout=args.stage_timeout,
                stall_timeout=args.stall_timeout,
                log_fp=log_fp,
                logger=logger,
            )
            sweeps.append(sweep_summary)
            if not ok:
                overall_ok = False
            if idx < args.repeat:
                logger.info(f"[PERIODIC] Aguardando {args.interval:.1f}s antes do próximo ciclo...")
                time.sleep(max(0.0, args.interval))

    final_report = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "overall_ok": overall_ok,
        "quick_mode": args.quick,
        "repeat": args.repeat,
        "log_file": os.path.relpath(log_path, ROOT_DIR).replace("\\", "/"),
        "stages_log_file": os.path.relpath(stages_log_path, ROOT_DIR).replace("\\", "/"),
        "sweeps": sweeps,
    }
    tmp_report = report_path + ".tmp"
    with open(tmp_report, "w", encoding="utf-8") as rf:
        json.dump(final_report, rf, indent=2, ensure_ascii=False)
    os.replace(tmp_report, report_path)

    if args.output_json:
        print(json.dumps(final_report, indent=2, ensure_ascii=False))
    else:
        print(f"\n[Test Health Suite] overall_ok={overall_ok} | log={final_report['log_file']} | report=logs/test_health/latest_report.json")
        for sw in sweeps:
            print(f"  Sweep {sw['sweep']}: preflight={sw['preflight_ok']} postflight={sw['postflight_ok']} leaks={len(sw['leaks'])}")
            for st in sw["stages"]:
                print(f"    - {st['name']:<34} {st['status']:<7} {st['duration_s']:>6.2f}s peak_rss={st['peak_rss_mb']:>6.1f}MB rc={st['returncode']}")
            if sw["leaks"]:
                print(f"    LEAKS: {sw['leaks']}")
            if sw.get("preflight_issues"):
                print(f"    PREFLIGHT_ISSUES: {sw['preflight_issues']}")

    return 0 if overall_ok else 1


if __name__ == "__main__":
    sys.exit(main())
