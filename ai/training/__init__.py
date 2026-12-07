"""
ai/training
===========
Pacote modular de orquestração e balanceamento de treinamento autônomo na GPU.
"""

import importlib

_EXPORTS = {
    "GPUTrainingOrchestrator": ("ai.training.orchestrator", "GPUTrainingOrchestrator"),
    "RoundRobinMatchupEngine": ("ai.training.matchup_engine", "RoundRobinMatchupEngine"),
    "kill_active_processes": ("ai.training.process_supervisor", "kill_active_processes"),
    "kill_orphan_bots": ("ai.training.process_supervisor", "kill_orphan_bots"),
    "is_process_alive": ("ai.training.process_supervisor", "is_process_alive"),
    "get_active_pids": ("ai.training.process_supervisor", "get_active_pids"),
    "wait_for_processes": ("ai.training.process_supervisor", "wait_for_processes"),
    "terminate_process_cleanly": ("ai.training.process_supervisor", "terminate_process_cleanly"),
    "get_assimilation_status": ("ai.training.assimilation", "get_assimilation_status"),
    "trigger_human_match_assimilation": ("ai.training.assimilation", "trigger_human_match_assimilation"),
    "clear_assimilation_status": ("ai.training.assimilation", "clear_assimilation_status"),
}

__all__ = list(_EXPORTS.keys())


def __getattr__(name: str):
    if name in _EXPORTS:
        mod_name, attr = _EXPORTS[name]
        return getattr(importlib.import_module(mod_name), attr)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
