"""Fixtures compartilhadas para a suíte de testes do FaB Talishar AI."""

import os
import tempfile
import pytest
import atexit
import shutil
import platform

if platform.system() == "Windows":
    pytest.skip("Testes requerem ambiente Linux/WSL2 para fcntl/atomic IO", allow_module_level=True)

_SESSION_TMP_DIR = tempfile.mkdtemp(prefix="fab_pytest_session_")
atexit.register(shutil.rmtree, _SESSION_TMP_DIR, ignore_errors=True)
_SESSION_LOGS_DIR = os.path.join(_SESSION_TMP_DIR, "logs")
_SESSION_CKPT_DIR = os.path.join(_SESSION_TMP_DIR, "checkpoints")
os.environ["FAB_STATS_DB_PATH"] = os.path.join(_SESSION_TMP_DIR, "session_talishar_stats.db")
os.environ["FAB_SIM2REAL_LOG_FILE"] = os.path.join(_SESSION_TMP_DIR, "session_sim2real_anomalies.jsonl")
os.environ["FAB_LOGS_DIR"] = _SESSION_LOGS_DIR
os.environ["FAB_ISMCTS_LOG_FILE"] = os.path.join(_SESSION_LOGS_DIR, "ismcts_decisions.jsonl")
os.environ["FAB_REPLAY_BUFFER_PATH"] = os.path.join(_SESSION_TMP_DIR, "replay_buffer.npz")
os.environ["FAB_CHECKPOINT_DIR"] = _SESSION_CKPT_DIR

try:
    from config.settings import SETTINGS as _SETTINGS
    object.__setattr__(_SETTINGS, "checkpoint_dir", _SESSION_CKPT_DIR)
    object.__setattr__(_SETTINGS, "teacher_checkpoint", os.path.join(_SESSION_CKPT_DIR, "teacher_latest.pt"))
    object.__setattr__(_SETTINGS, "student_checkpoint", os.path.join(_SESSION_CKPT_DIR, "nnue_latest.pt"))
except Exception:
    pass

try:
    import ai.bot_runtime.card_name_oracle as _oracle_mod
    _oracle_mod.STATS_DB_PATH = os.environ["FAB_STATS_DB_PATH"]
except Exception:
    pass

try:
    import ai.training.assimilation as _assim_mod
    _assim_mod.DATA_DIR = _SESSION_TMP_DIR
    _assim_mod.STATUS_FILE = os.path.join(_SESSION_TMP_DIR, ".human_assimilation.json")
except Exception:
    pass

try:
    import ai.equipment_learning as _eq_mod
    _session_eq_stats = os.path.join(_SESSION_TMP_DIR, "equipment_usage_stats.json")
    _eq_mod.STATS_FILE = _session_eq_stats
    _eq_mod._ENGINE_SINGLETON = None
    if hasattr(_eq_mod.EquipmentLearningEngine.__init__, "__defaults__"):
        _eq_mod.EquipmentLearningEngine.__init__.__defaults__ = (_session_eq_stats,)
except Exception:
    pass

try:
    import ai.turn_order_learning as _tol_mod
    _session_tol_file = os.path.join(_SESSION_TMP_DIR, "turn_order_stats.json")
    _tol_mod.TURN_ORDER_FILE = _session_tol_file
    _tol_mod._GLOBAL_TURN_ORDER_LEARNER = None
    if hasattr(_tol_mod.TurnOrderLearner.__init__, "__defaults__"):
        _tol_mod.TurnOrderLearner.__init__.__defaults__ = (_session_tol_file,)
except Exception:
    pass

try:
    import stats.tournament_manager as _tm_mod
    _tm_mod.DATA_DIR = _SESSION_TMP_DIR
    _tm_mod.STATS_FILE = os.path.join(_SESSION_TMP_DIR, "training_stats.json")
    _tm_mod.TOURNAMENT_RESULTS_FILE = os.path.join(_SESSION_TMP_DIR, "tournament_results.json")
except Exception:
    pass

from ai.policy.engine import PolicyEngine


def make_policy_engine(hero_name="generic", num_mcts_sims=0, use_gpu=False, **kwargs):
    """Factory para PolicyEngine com defaults seguros para testes unitários.

    Uso:
        pe = make_policy_engine()                           # genérico, sem MCTS
        pe = make_policy_engine("rhinar")                   # herói específico
        pe = make_policy_engine("marlinn", num_mcts_sims=5) # com MCTS
    """
    return PolicyEngine(hero_name=hero_name, num_mcts_sims=num_mcts_sims, use_gpu=use_gpu, **kwargs)


@pytest.fixture(autouse=True)
def _isolate_production_db_and_logs(tmp_path, monkeypatch):
    """Isola SQLite (stats.db), logs, checkpoints, buffers e stats em tmp_path durante todos os testes."""
    import stats.db
    import ai.sim2real_detector

    test_db = str(tmp_path / "test_talishar_stats.db")
    test_log = str(tmp_path / "test_sim2real_anomalies.jsonl")
    test_logs_dir = str(tmp_path / "logs")
    test_ckpt_dir = str(tmp_path / "checkpoints")
    test_ismcts_log = str(tmp_path / "logs" / "ismcts_decisions.jsonl")
    test_replay_buf = str(tmp_path / "replay_buffer.npz")

    monkeypatch.setenv("FAB_STATS_DB_PATH", test_db)
    monkeypatch.setenv("FAB_SIM2REAL_LOG_FILE", test_log)
    monkeypatch.setenv("FAB_LOGS_DIR", test_logs_dir)
    monkeypatch.setenv("FAB_ISMCTS_LOG_FILE", test_ismcts_log)
    monkeypatch.setenv("FAB_REPLAY_BUFFER_PATH", test_replay_buf)
    monkeypatch.setenv("FAB_CHECKPOINT_DIR", test_ckpt_dir)

    monkeypatch.setattr(stats.db, "_DEFAULT_DB_FILE", test_db)
    monkeypatch.setattr(stats.db, "DB_FILE", test_db)
    monkeypatch.setattr(ai.sim2real_detector, "_DEFAULT_LOG_FILE", test_log)
    monkeypatch.setattr(ai.sim2real_detector, "LOG_FILE", test_log)

    _settings_ref = None
    _orig_settings_ckpts = None
    try:
        from config.settings import SETTINGS as _settings_ref
        _orig_settings_ckpts = (
            _settings_ref.checkpoint_dir,
            _settings_ref.teacher_checkpoint,
            _settings_ref.student_checkpoint,
        )
        object.__setattr__(_settings_ref, "checkpoint_dir", test_ckpt_dir)
        object.__setattr__(_settings_ref, "teacher_checkpoint", str(tmp_path / "checkpoints" / "teacher_latest.pt"))
        object.__setattr__(_settings_ref, "student_checkpoint", str(tmp_path / "checkpoints" / "nnue_latest.pt"))
    except Exception:
        _settings_ref = None
        _orig_settings_ckpts = None
    try:
        import ai.bot_runtime.card_name_oracle as oracle_mod
        monkeypatch.setattr(oracle_mod, "STATS_DB_PATH", test_db)
    except Exception:
        pass
    try:
        import ai.training.orchestrator as orch_mod
        monkeypatch.setattr(orch_mod, "METRICS_FILE", str(tmp_path / "test_training_metrics.json"))
    except Exception:
        pass
    try:
        import ai.training.assimilation as assim_mod
        monkeypatch.setattr(assim_mod, "DATA_DIR", str(tmp_path))
        monkeypatch.setattr(assim_mod, "STATUS_FILE", str(tmp_path / ".human_assimilation.json"))
    except Exception:
        pass
    try:
        import ai.equipment_learning as eq_mod
        test_eq_stats = str(tmp_path / "equipment_usage_stats.json")
        monkeypatch.setattr(eq_mod, "STATS_FILE", test_eq_stats)
        monkeypatch.setattr(eq_mod, "_ENGINE_SINGLETON", None)
        if hasattr(eq_mod.EquipmentLearningEngine.__init__, "__defaults__"):
            monkeypatch.setattr(eq_mod.EquipmentLearningEngine.__init__, "__defaults__", (test_eq_stats,))
    except Exception:
        pass
    try:
        import ai.turn_order_learning as tol_mod
        test_tol_file = str(tmp_path / "turn_order_stats.json")
        monkeypatch.setattr(tol_mod, "TURN_ORDER_FILE", test_tol_file)
        monkeypatch.setattr(tol_mod, "_GLOBAL_TURN_ORDER_LEARNER", None)
        if hasattr(tol_mod.TurnOrderLearner.__init__, "__defaults__"):
            monkeypatch.setattr(tol_mod.TurnOrderLearner.__init__, "__defaults__", (test_tol_file,))
    except Exception:
        pass
    try:
        import stats.tournament_manager as tm_mod
        monkeypatch.setattr(tm_mod, "DATA_DIR", str(tmp_path))
        monkeypatch.setattr(tm_mod, "STATS_FILE", str(tmp_path / "training_stats.json"))
        monkeypatch.setattr(tm_mod, "TOURNAMENT_RESULTS_FILE", str(tmp_path / "tournament_results.json"))
    except Exception:
        pass

    ec_mod = None
    try:
        import ai.experience_collector as ec_mod
        monkeypatch.setattr(ec_mod, "_GLOBAL_BUFFER", None)
    except Exception:
        ec_mod = None

    try:
        yield
    finally:
        if _settings_ref is not None and _orig_settings_ckpts is not None:
            try:
                object.__setattr__(_settings_ref, "checkpoint_dir", _orig_settings_ckpts[0])
                object.__setattr__(_settings_ref, "teacher_checkpoint", _orig_settings_ckpts[1])
                object.__setattr__(_settings_ref, "student_checkpoint", _orig_settings_ckpts[2])
            except Exception:
                pass
        if ec_mod is not None:
            ec_mod._GLOBAL_BUFFER = None


@pytest.fixture
def policy_engine():
    """PolicyEngine genérico sem MCTS para testes rápidos."""
    return make_policy_engine()
