import json
import os
import pytest
from streamlit.testing.v1 import AppTest

import frontend_manager
import ui.helpers as ui_helpers
from stats.db import get_connection


DASHBOARD_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "dashboard.py"))

MENU_OPTIONS = [
    "🎮 Jogar no Talishar (Humano vs Bot)",
    "⚔️ Arena de Bots & Simulação",
    "⚡ Treinamento com GPU (Deep RL)",
    "🏆 Torneios Customizados",
    "📦 Gerenciador & Editor de Decks",
    "📈 Analytics & ELO por Deck",
    "🌐 Telemetria ISMCTS",
]


def _select_tab(at: AppTest, tab_label: str) -> AppTest:
    if hasattr(at, "segmented_control") and len(at.segmented_control) > 0:
        at.segmented_control(key="dashboard_active_tab").set_value(tab_label)
    else:
        at.session_state["dashboard_active_tab"] = tab_label
    return at.run()


@pytest.fixture
def patched_dashboard(monkeypatch, tmp_path):
    monkeypatch.setenv("FAB_DISABLE_WATCHER", "1")
    monkeypatch.setenv("TALISHAR_SKIP_GPU_PROBE", "1")
    monkeypatch.setenv("FAB_LOGS_DIR", str(tmp_path / "logs"))
    monkeypatch.setattr(frontend_manager, "ensure_ai_watcher_running", lambda *a, **kw: False)
    monkeypatch.setattr(frontend_manager, "is_frontend_running", lambda *a, **kw: False)
    monkeypatch.setattr(frontend_manager, "is_backend_running", lambda *a, **kw: False)
    monkeypatch.setattr(ui_helpers, "get_gpu_info", lambda: (False, "CPU", 0.0))
    for fn_name in (
        "get_cached_services_status",
        "get_cached_saved_decks",
        "get_cached_stats_data",
        "get_fast_line_count",
    ):
        fn = getattr(ui_helpers, fn_name, None)
        if fn is not None and hasattr(fn, "clear"):
            fn.clear()
    return tmp_path


def test_dashboard_switches_all_7_tabs_without_exception(patched_dashboard):
    at = AppTest.from_file(DASHBOARD_PATH, default_timeout=15).run()
    assert not at.exception
    for tab in MENU_OPTIONS:
        _select_tab(at, tab)
        assert not at.exception, f"Exception on tab {tab!r}: {at.exception}"


def test_tab3_training_presets_and_clear_buffer_confirmation(patched_dashboard):
    at = AppTest.from_file(DASHBOARD_PATH, default_timeout=15).run()
    _select_tab(at, MENU_OPTIONS[2])
    assert not at.exception
    assert at.session_state["training_preset_mode"] == "balanced"

    # Toggle Turbo preset
    turbo_btn = next(b for b in at.button if "Turbo" in b.label)
    turbo_btn.click().run()
    assert not at.exception
    assert at.session_state["training_preset_mode"] == "turbo"

    # Toggle back to Balanced preset
    balanced_btn = next(b for b in at.button if "Equilibrado" in b.label)
    balanced_btn.click().run()
    assert not at.exception
    assert at.session_state["training_preset_mode"] == "balanced"

    # Clear Replay Buffer confirmation toggle -> Cancel
    clear_btn = next(b for b in at.button if "Limpar Replay Buffer" in b.label)
    clear_btn.click().run()
    assert not at.exception
    assert at.session_state["confirm_clear_buffer"] is True
    assert any("Tem certeza que deseja limpar o Replay Buffer" in w.value for w in at.warning)

    cancel_btn = next(b for b in at.button if "Cancelar" in b.label)
    cancel_btn.click().run()
    assert not at.exception
    assert at.session_state["confirm_clear_buffer"] is False


def test_tab4_tournament_less_than_two_decks_warning(patched_dashboard):
    at = AppTest.from_file(DASHBOARD_PATH, default_timeout=15).run()
    _select_tab(at, MENU_OPTIONS[3])
    assert not at.exception

    start_btn = next(b for b in at.button if "Iniciar Torneio" in b.label)
    start_btn.click().run()
    assert not at.exception
    assert any("Selecione pelo menos 2 decks" in w.value for w in at.warning)


def test_tab6_analytics_shadow_mode_section(patched_dashboard):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO shadow_steps (room_id, turn, hero, phase, card_id, diffs_json, confounded) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("room_test", 1, "boltyn", "M", "snatch_red", "{}", 0),
        )
        conn.commit()

    at = AppTest.from_file(DASHBOARD_PATH, default_timeout=15).run()
    _select_tab(at, MENU_OPTIONS[5])
    assert not at.exception
    assert any("Shadow Mode" in m.value for m in at.markdown)
    assert any(m.label == "Passos Avaliados" for m in at.metric)


def test_tab7_ismcts_jsonl_rendering(patched_dashboard):
    logs_dir = patched_dashboard / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = logs_dir / "ismcts_decisions.jsonl"
    sample = {
        "timestamp": "2026-12-07T08:00:00Z",
        "turn": 3,
        "phase": "M",
        "chosen": "snatch_red",
        "confidence": 0.85,
        "mcts_value_root": 0.42,
        "worlds_sampled": 4,
        "total_votes": 64,
    }
    jsonl_path.write_text(json.dumps(sample) + "\n", encoding="utf-8")

    at = AppTest.from_file(DASHBOARD_PATH, default_timeout=15).run()
    _select_tab(at, MENU_OPTIONS[6])
    assert not at.exception
    assert any(m.label == "Decisões Registradas" for m in at.metric)
    assert len(at.dataframe) >= 1
