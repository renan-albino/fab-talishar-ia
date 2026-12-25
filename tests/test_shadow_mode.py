"""Testes unitários para ai/shadow_mode.py e proteção de flush em client.py."""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from ai import shadow_mode
from ai.bot_runtime.client import FabBotClient
from ai.policy.opponent_tracker import OpponentTracker


def test_shadow_mode_flush_is_human_with_opponent_tracker_does_not_raise():
    """Garante que OpponentTracker em pre_state não gera TypeError em modo Human_vs_Bot."""
    tracker = OpponentTracker()
    client = SimpleNamespace(
        room_id="12345",
        name="AIMaster_Bot",
        deck_name="cindra",
        hero_name="cindra",
    )
    pre_state = {
        "turnNo": 1,
        "turnPhase": "M",
        "playerHealth": 40,
        "opponentHealth": 40,
        "playerHand": [],
        "opponent_tracker": tracker,
    }
    post_state = {
        "turnNo": 1,
        "turnPhase": "M",
        "playerHealth": 40,
        "opponentHealth": 40,
        "playerHand": [],
    }
    expected = {"hand_count": 0, "player_health": 40, "opponent_health": 40}
    pending = (expected, pre_state, 27, "test_card")

    captured_params = {}
    mock_cursor = MagicMock()

    def _capture_execute(sql, params):
        captured_params["params"] = params

    mock_cursor.execute.side_effect = _capture_execute
    mock_conn = MagicMock()
    mock_conn.__enter__.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cursor

    with patch("ai.shadow_mode.get_connection", return_value=mock_conn):
        shadow_mode.flush(client, pending, post_state)

    assert "params" in captured_params
    pre_state_json = captured_params["params"][8]
    assert pre_state_json is not None
    parsed = json.loads(pre_state_json)
    assert "opponent_tracker" not in parsed
    assert parsed["turnNo"] == 1


def test_handle_game_tick_clears_pending_shadow_even_when_flush_raises():
    """Garante que _pending_shadow é limpo e exceção no flush não bloqueia o tick."""
    bot = FabBotClient.__new__(FabBotClient)
    bot.name = "AIMaster_Bot"
    bot.room_id = "Human_vs_Bot_1"
    bot.player_id = 2
    bot.hero_name = "cindra"
    bot.deck_url = "decks/cindra.json"
    bot.metrics = {"status": "Em Andamento"}
    bot.debug = MagicMock()
    bot.error = MagicMock()
    bot.info = MagicMock()
    bot.log = MagicMock()
    bot.decide_and_act = MagicMock()
    bot.save_metrics_throttled = MagicMock()
    bot._observe_human_move = MagicMock()
    bot._pending_shadow = ({"hand_count": 4}, {"turnNo": 1}, 27, "card_x")

    state = {
        "turnNo": 1,
        "turnPhase": "M",
        "playerHealth": 40,
        "opponentHealth": 40,
        "playerHand": [],
        "havePriority": True,
        "chatLog": "",
    }

    with patch("ai.bot_runtime.client.shadow_mode.flush", side_effect=RuntimeError("boom")), \
         patch("ai.bot_runtime.client.match_tracker") as mock_mt:
        mock_mt.check_stalemate_and_timeout.return_value = (False, "")
        bot.handle_game_tick(state)

    assert bot._pending_shadow is None
    assert bot._last_state is state
    bot.decide_and_act.assert_called_once_with(state)
    bot.debug.assert_called()
