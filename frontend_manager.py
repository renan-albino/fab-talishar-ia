import os
import sys
import subprocess
import requests
import time
import json
import uuid
import socket
import threading
from urllib.parse import urlparse
from typing import Dict, Any, Optional

from ai.logger import get_logger, get_logs_dir

logger = get_logger("frontend_manager")

BACKEND_URL = os.environ.get("FAB_BACKEND_URL", "http://localhost:8080/game").rstrip("/")
FRONTEND_URL = os.environ.get("FAB_FRONTEND_URL", "http://localhost:3000").rstrip("/")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_VENV_PY = os.path.join(BASE_DIR, "venv", "bin", "python")
PYTHON_BIN = _VENV_PY if os.path.exists(_VENV_PY) else sys.executable


def _resolve_logs_dir() -> str:
    return get_logs_dir(os.path.join(BASE_DIR, "logs")) if os.environ.get("FAB_LOGS_DIR") else os.path.join(BASE_DIR, "logs")

def _url_host_port(url: str, default_port: int):
    parsed = urlparse(url)
    return parsed.hostname or "127.0.0.1", parsed.port or (443 if parsed.scheme == "https" else default_port)

def _is_port_open(port: int, host: str = "127.0.0.1", timeout: float = 0.05) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False

def is_backend_running(deep: bool = False) -> bool:
    host, port = _url_host_port(BACKEND_URL, 8080)
    if not _is_port_open(port, host=host):
        return False
    if not deep:
        return True
    try:
        r = requests.get(f"{BACKEND_URL}/APIs/GetGameList.php", timeout=0.5)
        return r.status_code == 200
    except Exception as e:
        logger.warning(f"Falha ao verificar backend: {e}")
        return False

def is_frontend_running(deep: bool = False) -> bool:
    host, port = _url_host_port(FRONTEND_URL, 3000)
    if not _is_port_open(port, host=host):
        return False
    if not deep:
        return True
    try:
        r = requests.get(FRONTEND_URL, timeout=3.0)
        return r.status_code == 200
    except Exception as e:
        logger.warning(f"Falha ao verificar frontend: {e}")
        return False

def start_backend() -> bool:
    try:
        talishar_dir = os.path.join(BASE_DIR, "Talishar")
        decks_link = os.path.join(talishar_dir, "decks")
        if not os.path.exists(decks_link) and not os.path.islink(decks_link):
            os.symlink("../decks", decks_link)
        cmd = ["docker", "compose"] if subprocess.run(["which", "docker-compose"], capture_output=True).returncode != 0 else ["docker-compose"]
        subprocess.run(cmd + ["up", "-d"], cwd=talishar_dir, check=True)
        time.sleep(3)
        return is_backend_running(deep=True)
    except Exception as e:
        print(f"Erro ao iniciar backend: {e}")
        return False

def start_frontend() -> bool:
    if is_frontend_running(deep=False):
        return True
    try:
        logs_dir = _resolve_logs_dir()
        os.makedirs(logs_dir, exist_ok=True)
        fe_dir = os.path.join(BASE_DIR, "Talishar-FE")
        local_vite = os.path.join(fe_dir, "node_modules", ".bin", "vite")
        cmd = [local_vite, "--port", "3000", "--host"] if os.path.exists(local_vite) else ["npx", "vite", "--port", "3000", "--host"]
        with open(os.path.join(logs_dir, "frontend.log"), "a") as log_f:
            subprocess.Popen(
                cmd,
                cwd=fe_dir,
                stdout=log_f,
                stderr=log_f,
                start_new_session=True
            )
        for _ in range(40):
            time.sleep(0.5)
            if is_frontend_running(deep=False):
                return True
        return is_frontend_running(deep=False)
    except Exception as e:
        logger.error(f"Erro ao iniciar frontend: {e}")
        return False
_watcher_thread = None
_active_bot_procs = {}

def _default_bot_deck() -> str:
    decks_dir = os.path.join(BASE_DIR, "decks")
    if os.path.exists(os.path.join(decks_dir, "jarl.json")):
        return "jarl"
    if os.path.isdir(decks_dir):
        for fname in sorted(os.listdir(decks_dir)):
            if fname.endswith(".json"):
                return fname[:-5]
    return "jarl"

def _prune_bot_procs():
    for g_id in [k for k, p in list(_active_bot_procs.items()) if p.poll() is not None]:
        _active_bot_procs.pop(g_id, None)

def _register_bot_proc(game_id: str, proc: subprocess.Popen):
    _prune_bot_procs()
    _active_bot_procs[str(game_id)] = proc

def _ai_watcher_loop():
    games_dir = os.path.join(BASE_DIR, "Talishar", "Games")
    while True:
        try:
            if os.path.exists(games_dir):
                for g_id in os.listdir(games_dir):
                    g_path = os.path.join(games_dir, g_id)
                    if not os.path.isdir(g_path):
                        continue
                    flag_file = os.path.join(g_path, "p2_bot_needed.txt")
                    if os.path.exists(flag_file):
                        default_deck = _default_bot_deck()
                        try:
                            with open(flag_file, "r") as ff:
                                bot_deck = ff.read().strip() or default_deck
                        except Exception as e:
                            logger.warning(f"Erro lendo p2_bot_needed.txt: {e}")
                            continue

                        logs_dir = _resolve_logs_dir()
                        os.makedirs(logs_dir, exist_ok=True)
                        bot_log_path = os.path.join(logs_dir, f"Human_vs_Bot_{g_id}.log")
                        try:
                            with open(bot_log_path, "a") as out_f:
                                proc = subprocess.Popen(
                                    [
                                        PYTHON_BIN,
                                        "-u",
                                        os.path.join(BASE_DIR, "bot_client.py"),
                                        "--room", str(g_id),
                                        "--deck", f"decks/{bot_deck}.json",
                                        "--role", "join",
                                        "--name", "AIMaster_Bot"
                                    ],
                                    cwd=BASE_DIR,
                                    stdout=out_f,
                                    stderr=out_f,
                                    start_new_session=True
                                )
                            _register_bot_proc(str(g_id), proc)
                            try:
                                os.remove(flag_file)
                            except OSError:
                                pass
                        except Exception as e:
                            logger.warning(f"Erro ao iniciar bot para sala {g_id}: {e}")
        except Exception:
            pass

        _prune_bot_procs()
        time.sleep(0.3)

def ensure_ai_watcher_running():
    global _watcher_thread
    if _watcher_thread is None or not _watcher_thread.is_alive():
        _watcher_thread = threading.Thread(target=_ai_watcher_loop, daemon=True)
        _watcher_thread.start()

def stop_frontend() -> bool:
    try:
        subprocess.run(["pkill", "-f", "vite.*3000"], check=False)
        time.sleep(1)
        return not is_frontend_running()
    except Exception:
        return False

def create_human_vs_bot_match(
    player_deck_slug: str,
    bot_deck_slug: str,
    format_code: str = "cc",
    mcts_sims: Optional[int] = 10,
    ismcts_concurrency: Optional[str] = "threads",
    device: Optional[str] = None,
    torch_threads: Optional[int] = 2,
) -> Dict[str, Any]:
    """
    Cria uma partida no backend do Talishar para o jogador humano (Player 1)
    e inicializa o bot inteligente (bot_client.py) conectado como Player 2.
    """
    if not is_backend_running():
        start_backend()
    if not is_frontend_running():
        start_frontend()

    deck_path = os.path.join(BASE_DIR, "decks", f"{player_deck_slug}.json") if not player_deck_slug.endswith(".json") else os.path.join(BASE_DIR, "decks", player_deck_slug)
    if not os.path.exists(deck_path):
        deck_path = os.path.join(BASE_DIR, player_deck_slug)
    deck_data = None
    if os.path.exists(deck_path):
        try:
            with open(deck_path, "r", encoding="utf-8") as f:
                deck_data = json.load(f)
        except Exception as e:
            logger.warning(f"Erro ao carregar deck {deck_path}: {e}")

    # Normalização de caminhos locais e links remotos de decks
    if str(player_deck_slug).startswith("http://") or str(player_deck_slug).startswith("https://"):
        player_deck_link = player_deck_slug
    else:
        clean_slug = player_deck_slug[:-5] if player_deck_slug.endswith(".json") else player_deck_slug
        clean_slug = clean_slug[6:] if clean_slug.startswith("decks/") else clean_slug
        player_deck_link = f"decks/{clean_slug}.json"

    if str(bot_deck_slug).startswith("http://") or str(bot_deck_slug).startswith("https://"):
        bot_deck_param = bot_deck_slug
    else:
        clean_b_slug = bot_deck_slug[:-5] if bot_deck_slug.endswith(".json") else bot_deck_slug
        clean_b_slug = clean_b_slug[6:] if clean_b_slug.startswith("decks/") else clean_b_slug
        bot_deck_param = f"decks/{clean_b_slug}.json"

    # 1. Cria a sala no Talishar para o Player 1
    create_payload = {
        "format": format_code.lower(),
        "visibility": "private",
        "fabdb": player_deck_link,
        "deck": deck_data,
        "gameDescription": "Humano vs AI Master"
    }

    try:
        resp = requests.post(
            f"{BACKEND_URL}/APIs/CreateGame.php",
            json=create_payload,
            headers={"Content-Type": "application/json"},
            timeout=5
        )
        try:
            data = resp.json()
        except Exception:
            return {
                "success": False,
                "error": f"Resposta inválida do backend Talishar (HTTP {resp.status_code}): {resp.text[:300]}"
            }
    except Exception as e:
        return {"success": False, "error": f"Falha na comunicacao com o backend Talishar: {e}"}

    if "error" in data:
        return {"success": False, "error": data["error"]}

    game_name = str(data.get("gameName", ""))
    auth_key = str(data.get("authKey", ""))

    if not game_name:
        return {"success": False, "error": "Nome do jogo invalido retornado pelo Talishar."}

    # 2. Conecta o Bot como Player 2 na mesma sala em background
    logs_dir = _resolve_logs_dir()
    os.makedirs(logs_dir, exist_ok=True)
    bot_log_path = os.path.join(logs_dir, f"Human_vs_Bot_{game_name}.log")

    bot_cmd = [
        PYTHON_BIN, "-u", os.path.join(BASE_DIR, "bot_client.py"),
        "--room", game_name,
        "--deck", bot_deck_param,
        "--role", "join",
        "--name", "AIMaster_Bot",
    ]
    if mcts_sims is not None:
        bot_cmd.extend(["--mcts-sims", str(mcts_sims)])
    if ismcts_concurrency:
        bot_cmd.extend(["--ismcts-concurrency", str(ismcts_concurrency)])
    if device:
        bot_cmd.extend(["--device", str(device)])
    if torch_threads:
        bot_cmd.extend(["--torch-threads", str(torch_threads)])

    with open(bot_log_path, "w") as out_f:
        bot_proc = subprocess.Popen(
            bot_cmd,
            cwd=BASE_DIR,
            stdout=out_f,
            stderr=out_f,
            start_new_session=True
        )
    _register_bot_proc(game_name, bot_proc)

    # 3. Monta os links de redirecionamento para o frontend
    game_url = f"{FRONTEND_URL}/?gameName={game_name}&playerID=1&authKey={auth_key}"
    lobby_url = f"{FRONTEND_URL}/game/lobby/{game_name}?playerID=1&authKey={auth_key}"

    return {
        "success": True,
        "game_name": game_name,
        "auth_key": auth_key,
        "player_id": 1,
        "game_url": game_url,
        "lobby_url": lobby_url,
        "bot_pid": bot_proc.pid,
        "bot_deck": bot_deck_slug,
        "player_deck": player_deck_slug
    }


def is_bot_running_for_game(game_name: str) -> bool:
    """Verifica se há um processo do bot em execução ativa para a sala especificada."""
    try:
        import psutil
        for p in psutil.process_iter(['cmdline', 'status']):
            if p.info.get('status') == psutil.STATUS_ZOMBIE:
                continue
            cmd = p.info.get('cmdline') or []
            target = str(game_name)
            has_bot = any("bot_client.py" in str(arg) for arg in cmd)
            has_room = any(
                (str(cmd[i]) == "--room" and i + 1 < len(cmd) and str(cmd[i + 1]) == target)
                or str(cmd[i]) == f"--room={target}"
                for i in range(len(cmd))
            )
            if has_bot and has_room:
                return True
    except Exception:
        pass
    return False


def reconnect_bot_to_match(
    game_name: str,
    bot_deck_slug: str,
    mcts_sims: Optional[int] = 10,
    ismcts_concurrency: Optional[str] = "threads",
    device: Optional[str] = None,
    torch_threads: Optional[int] = 2,
) -> Dict[str, Any]:
    """Reconecta o Bot AI a uma partida existente cujo processo anterior foi encerrado."""
    clean_b_slug = bot_deck_slug[:-5] if bot_deck_slug.endswith(".json") else bot_deck_slug
    clean_b_slug = clean_b_slug[6:] if clean_b_slug.startswith("decks/") else clean_b_slug
    bot_deck_param = f"decks/{clean_b_slug}.json"

    logs_dir = _resolve_logs_dir()
    os.makedirs(logs_dir, exist_ok=True)
    bot_log_path = os.path.join(logs_dir, f"Human_vs_Bot_{game_name}.log")

    bot_cmd = [
        PYTHON_BIN, "-u", os.path.join(BASE_DIR, "bot_client.py"),
        "--room", str(game_name),
        "--deck", bot_deck_param,
        "--role", "join",
        "--name", "AIMaster_Bot",
    ]
    if mcts_sims is not None:
        bot_cmd.extend(["--mcts-sims", str(mcts_sims)])
    if ismcts_concurrency:
        bot_cmd.extend(["--ismcts-concurrency", str(ismcts_concurrency)])
    if device:
        bot_cmd.extend(["--device", str(device)])
    if torch_threads:
        bot_cmd.extend(["--torch-threads", str(torch_threads)])

    with open(bot_log_path, "a") as out_f:
        bot_proc = subprocess.Popen(
            bot_cmd,
            cwd=BASE_DIR,
            stdout=out_f,
            stderr=out_f,
            start_new_session=True
        )
    _register_bot_proc(game_name, bot_proc)
    return {"success": True, "bot_pid": bot_proc.pid}
