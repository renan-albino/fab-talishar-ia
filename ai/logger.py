"""
ai/logger.py
============
Logger centralizado do FAB AI Engine.

Todos os módulos devem usar este logger em vez de print() ou except-pass silencioso.
Formato padronizado com timestamp, nível e módulo de origem.
"""

import logging
from logging.handlers import RotatingFileHandler
import os
import sys

_LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
_LOG_DATEFMT = "%H:%M:%S"


def get_logs_dir(default: str = "logs") -> str:
    """Retorna o diretório de logs configurado via FAB_LOGS_DIR ou o padrão."""
    return os.environ.get("FAB_LOGS_DIR") or default


class _LazyRotatingFileHandler(RotatingFileHandler):
    """RotatingFileHandler que cria o diretório pai apenas quando o arquivo é aberto."""

    def _open(self):
        parent = os.path.dirname(self.baseFilename)
        if parent:
            os.makedirs(parent, exist_ok=True)
        return super()._open()


def _build_file_handler(log_file: str, level: int = logging.INFO) -> logging.Handler:
    handler = _LazyRotatingFileHandler(
        log_file, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8", delay=True
    )
    handler.setFormatter(logging.Formatter(_LOG_FORMAT, datefmt=_LOG_DATEFMT))
    handler.setLevel(level)
    return handler


def configure_file_logging(log_file: str, level: int = logging.INFO) -> logging.Handler:
    """Anexa um RotatingFileHandler ao namespace fab_ai e aos loggers já criados."""
    handler = _build_file_handler(log_file, level=level)
    logging.getLogger("fab_ai").addHandler(handler)
    for name, existing in logging.Logger.manager.loggerDict.items():
        if name.startswith("fab_ai.") and isinstance(existing, logging.Logger):
            if not any(getattr(h, "baseFilename", None) == handler.baseFilename for h in existing.handlers):
                existing.addHandler(handler)
    return handler


def get_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    """Retorna um logger configurado com formato padronizado."""
    logger = logging.getLogger(f"fab_ai.{name}")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter(_LOG_FORMAT, datefmt=_LOG_DATEFMT))
        logger.addHandler(handler)
        logger.setLevel(level)
        logger.propagate = False
        for h in logging.getLogger("fab_ai").handlers:
            if isinstance(h, logging.FileHandler):
                logger.addHandler(h)
    log_file = os.environ.get("FAB_LOG_FILE")
    if not log_file and os.environ.get("FAB_LOG_TO_FILE") == "1":
        safe_name = name.replace("/", "_").replace("\\", "_")
        log_file = os.path.join(get_logs_dir(), f"{safe_name}.log")
    if log_file:
        abs_path = os.path.abspath(log_file)
        if not any(getattr(h, "baseFilename", None) == abs_path for h in logger.handlers):
            logger.addHandler(_build_file_handler(log_file, level=level))
    return logger
