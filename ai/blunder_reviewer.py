"""
ai/blunder_reviewer.py
======================
Módulo de Revisão Automática de Blunders e Análise Pós-Jogo de Trajetórias.

Examina a sequência de lances executados em uma partida e identifica momentos críticos
onde a vantagem da mesa oscilou drasticamente (blunders, imprecisões e viradas).
Gera pesos de prioridade para o Prioritized Experience Replay (PER), permitindo que a
Rede Neural foque o aprendizado nos erros mais graves e nas jogadas decisivas.
"""

from typing import List, Any, Tuple, Dict, Optional
import numpy as np


def review_trajectory_for_blunders(
    trajectory: List[Any],
    winner_player_id: int,
    bot_player_id: int = 1,
) -> Tuple[List[float], Dict[str, Any]]:
    """
    Analisa os passos de uma trajetória e calcula pesos de prioridade para PER.

    Critérios:
      - Blunder severo (delta eval <= -3.0): peso 3.5 (foco máximo de correção).
      - Imprecisão / Erro tático (delta eval <= -1.5): peso 2.0.
      - Lance brilhante / Virada (delta eval >= +3.0): peso 2.0.
      - Lances normais / estáveis: peso 1.0.
      - Lances finais de derrota (últimos 2 passos): peso mínimo 2.5 para isolar o erro final.

    Retorna:
      (weights, stats_summary)
    """
    n_steps = len(trajectory)
    if n_steps == 0:
        return [], {"blunders": 0, "inaccuracies": 0, "brilliants": 0, "total_steps": 0}

    weights = [1.0] * n_steps
    evals = []

    # Extrai o board_eval registrado em cada passo (se disponível)
    for step in trajectory:
        b_eval = step[3] if len(step) > 3 and step[3] is not None else 0.0
        try:
            evals.append(float(b_eval))
        except (ValueError, TypeError):
            evals.append(0.0)

    blunder_count = 0
    inaccuracy_count = 0
    brilliant_count = 0

    # Calcula deltas de avaliação entre passos sucessivos
    step_swings = []
    for i in range(n_steps - 1):
        step_pid = trajectory[i][2] if len(trajectory[i]) > 2 else bot_player_id
        is_my_step = (step_pid == bot_player_id)
        delta = evals[i + 1] - evals[i]
        step_swings.append(delta if is_my_step else -delta)

    from config.settings import SETTINGS
    blunder_thresh = getattr(SETTINGS, "blunder_threshold", -3.0)
    inacc_thresh = getattr(SETTINGS, "inaccuracy_threshold", -1.5)
    brill_thresh = getattr(SETTINGS, "brilliant_threshold", 3.0)
    reversal_thresh = getattr(SETTINGS, "blunder_reversal_threshold", 2.0)
    attenuated_weight = getattr(SETTINGS, "attenuated_blunder_weight", 1.5)

    for i in range(n_steps - 1):
        step_swing = step_swings[i]

        if step_swing <= blunder_thresh:
            # Consistência temporal: se um suposto blunder for seguido imediatamente
            # por reversão favorável, atenua o peso (blefe / assimetria de informação oculta)
            is_reversal = (i + 1 < len(step_swings)) and (step_swings[i + 1] >= reversal_thresh)
            if is_reversal:
                weights[i] = attenuated_weight
            else:
                weights[i] = 3.5
                blunder_count += 1
        elif step_swing <= inacc_thresh:
            weights[i] = 2.0
            inaccuracy_count += 1
        elif step_swing >= brill_thresh:
            weights[i] = 2.0
            brilliant_count += 1

    # Se o bot perdeu a partida, os últimos passos contêm o erro letal
    if winner_player_id in (1, 2) and winner_player_id != bot_player_id:
        for idx in range(max(0, n_steps - 2), n_steps):
            weights[idx] = max(weights[idx], 2.5)

    stats = {
        "blunders": blunder_count,
        "inaccuracies": inaccuracy_count,
        "brilliants": brilliant_count,
        "total_steps": n_steps,
        "avg_weight": float(np.mean(weights)) if weights else 1.0,
    }

    return weights, stats


def generate_tactical_coaching_report(
    trajectory: List[Any],
    ismcts_logs: Optional[List[Dict[str, Any]]] = None,
    bot_player_id: int = 1,
) -> List[Dict[str, Any]]:
    """
    Analisa a trajetória e os logs contrafactuais do ISMCTS/Teacher (quando disponíveis)
    para gerar um relatório tático pós-partida (blunders, imprecisões, perda de EV e melhores alternativas).
    """
    n_traj = len(trajectory or [])
    logs_list = list(ismcts_logs or [])
    n_total = max(n_traj, len(logs_list))
    if n_total == 0:
        return []

    evals: List[float] = []
    for step in (trajectory or []):
        b_eval = step[3] if isinstance(step, (list, tuple)) and len(step) > 3 and step[3] is not None else 0.0
        try:
            evals.append(float(b_eval))
        except (ValueError, TypeError):
            evals.append(0.0)

    step_swings: List[float] = []
    for i in range(max(0, n_traj - 1)):
        step = trajectory[i]
        step_pid = step[2] if isinstance(step, (list, tuple)) and len(step) > 2 else bot_player_id
        is_my_step = (step_pid == bot_player_id)
        delta = evals[i + 1] - evals[i]
        step_swings.append(delta if is_my_step else -delta)

    log_by_step: Dict[int, Dict[str, Any]] = {}
    for idx, entry in enumerate(logs_list):
        if isinstance(entry, dict):
            s_idx = entry.get("step_index", idx)
            try:
                log_by_step[int(s_idx)] = entry
            except (ValueError, TypeError):
                log_by_step[idx] = entry

    report: List[Dict[str, Any]] = []
    for i in range(n_total):
        step_swing = float(step_swings[i]) if i < len(step_swings) else 0.0
        log_entry = log_by_step.get(i) if i in log_by_step else (logs_list[i] if i < len(logs_list) and n_traj == 0 else None)

        turn_num = 1
        phase_str = "M"
        played_name = f"step_{i}"
        best_alt_name = played_name
        ev_loss = 0.0
        top_alts_list: List[Dict[str, Any]] = []

        if isinstance(log_entry, dict):
            turn_num = int(log_entry.get("turn", log_entry.get("turnNo", 1)) or 1)
            phase_str = str(log_entry.get("phase", log_entry.get("turnPhase", "M")) or "M")
            inner = log_entry.get("ismcts_log") if isinstance(log_entry.get("ismcts_log"), dict) else log_entry
            played_name = str(
                log_entry.get("chosen_action")
                or inner.get("chosen")
                or log_entry.get("chosen")
                or played_name
            )
            best_alt_name = played_name

            level1 = inner.get("level1_summary") if isinstance(inner, dict) else None
            if isinstance(level1, dict) and level1:
                alts = []
                for act_name, st in level1.items():
                    if isinstance(st, dict):
                        mq = float(st.get("mean_q", 0.0) or 0.0)
                        vt = int(st.get("votes", 0) or 0)
                        mp = float(st.get("mean_prior", 0.0) or 0.0)
                    else:
                        mq, vt, mp = 0.0, 0, 0.0
                    alts.append({
                        "action": str(act_name),
                        "mean_q": round(mq, 4),
                        "votes": vt,
                        "mean_prior": round(mp, 4),
                    })
                alts.sort(key=lambda x: (x["mean_q"], x["votes"]), reverse=True)
                top_alts_list = alts[:3]
                best_alt_name = alts[0]["action"]
                best_q = float(alts[0]["mean_q"])
                if played_name in level1 and isinstance(level1[played_name], dict):
                    played_q = float(level1[played_name].get("mean_q", best_q) or 0.0)
                else:
                    matched_q = [a["mean_q"] for a in alts if a["action"].lower() == played_name.lower()]
                    played_q = float(matched_q[0]) if matched_q else best_q
                ev_loss = max(0.0, best_q - played_q)
            elif isinstance(log_entry.get("candidates"), list) and log_entry["candidates"]:
                cands = [c for c in log_entry["candidates"] if isinstance(c, dict)]
                if cands:
                    cands_sorted = sorted(cands, key=lambda c: float(c.get("teacher_score", c.get("score", 0.0)) or 0.0), reverse=True)
                    top_alts_list = [
                        {
                            "action": str(c.get("name", "unknown")),
                            "teacher_score": round(float(c.get("teacher_score", c.get("score", 0.0)) or 0.0), 3),
                        }
                        for c in cands_sorted[:3]
                    ]
                    best_alt_name = str(cands_sorted[0].get("name", played_name))

        if step_swing <= -1.5 or ev_loss >= 0.10:
            severity = "BLUNDER" if (step_swing <= -3.0 or ev_loss >= 0.25) else "INACCURACY"
            if ev_loss >= 0.10 and best_alt_name != played_name:
                note_str = (
                    f"[{severity}] Turno {turn_num} (Fase {phase_str}): Jogou '{played_name}', "
                    f"mas '{best_alt_name}' apresentava EV superior (-{ev_loss:.3f} Q, swing {step_swing:+.2f})."
                )
            else:
                note_str = (
                    f"[{severity}] Turno {turn_num} (Fase {phase_str}): Oscilação negativa de mesa ({step_swing:+.2f}) "
                    f"após '{played_name}'. Alternativa sugerida: '{best_alt_name}'."
                )
            report.append({
                "step_index": i,
                "turn": turn_num,
                "phase": phase_str,
                "severity": severity,
                "played_action": played_name,
                "best_alternative": best_alt_name,
                "ev_loss": round(float(ev_loss), 4),
                "board_eval_swing": round(float(step_swing), 3),
                "top_alternatives": top_alts_list,
                "coaching_note": note_str,
            })

    return report
