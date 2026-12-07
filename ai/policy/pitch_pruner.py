"""
ai/policy/pitch_pruner.py
========================
Módulo de poda e seleção de cartas para pitch (Pitch Efficiency com ISMCTS).
"""

from typing import Optional, Tuple, Any


def select_best_pitch_card(engine: Any, state: dict, target_cost: int = 1) -> Optional[Tuple[int, str, int, str]]:
    """
    Seleciona a melhor carta da mão para dar pitch, priorizando eficiência de recursos
    (Azul 3 > Amarelo 2 > Vermelho 1) e penalizando estritamente peças reservadas do TurnPlan.
    """
    engine.last_pitch_policy_dist = None
    engine.last_pitch_policy_k = None
    engine.last_pitch_candidates = []
    engine.last_pitch_ismcts_log = None
    hand = state.get("playerHand", [])
    if not hand:
        return None

    turn_plan = engine.strategy.analyze_turn_plan(state)
    pitch_candidates = []
    
    # Recursos flutuantes disponíveis
    floating_res, _ = engine.calculate_available_resources(state)
    missing_cost = max(1, target_cost - floating_res)

    for idx, c in enumerate(hand):
        info = engine.extract_card_info(c)
        c_clean_name = str(c.get("cardNumber") or info["name"]).lower()

        # Regra Oficial de FaB: Cartas sem pitch (pitch <= 0, ex: Gorganian Tome)
        # NUNCA podem ser dadas pitch! Ignora imediatamente para evitar loop no servidor.
        if int(info.get("pitch", 1)) <= 0 or "gorganian" in c_clean_name:
            continue

        c_action = info["action"] if info["action"] > 0 else 27
        score = engine.strategy.evaluate_pitch_card(
            info["name"], info["pitch"], info["cost"], info["power"], info["has_go_again"]
        )
        # Poda estrita de pitch: JAMAIS dar pitch em finalizador reservado do plano ofensivo
        is_reserved_finisher = (
            (info["name"] in turn_plan.reserved_card_names or c_clean_name in turn_plan.reserved_card_names)
            and info["pitch"] == 1
        )
        if is_reserved_finisher:
            score -= 100.0

        # Poda estrita: dar pitch em carta vermelha com alto poder (power >= 4)
        # é penalizado pesadamente a menos que seja a única carta da mão
        if info["pitch"] == 1 and info["power"] >= 4:
            score -= 3.0
            
        # Consciência de custo: Priorizar exatidão ou sobra útil
        if info["pitch"] == missing_cost:
            score += 5.0  # Match exato de pitch é ideal
        elif info["pitch"] > missing_cost:
            # Overpitching: Só faz sentido se for Azul e pretendemos usar a sobra
            if info["pitch"] == 3:
                score += 3.0
            else:
                score -= 1.0 # Penaliza overpitch ineficiente
        elif info["pitch"] < missing_cost:
            # Underpitching: Precisaremos de outra carta. Azuis são melhores para isso.
            if info["pitch"] == 3:
                score += 4.0

        # Deck Damage: Se o deck está ficando vazio (< 15 cartas), estamos chegando ao segundo ciclo.
        deck_count = int(state.get("playerDeckCount", state.get("deck_count", 30)))
        if deck_count < 15:
            fatigue_bonus = (info.get("power", 0) * 0.5 + info.get("defense", 0)) * 0.5
            score += fatigue_bonus

        pitch_candidates.append({
            "type": "pitch",
            "idx": idx,
            "slot_idx": idx,
            "card_id": str(c.get("actionDataOverride") or c.get("uniqueID") or idx),
            "mode": c_action,
            "name": info["name"],
            "pitch": info["pitch"],
            "score": score
        })

    pitch_candidates.sort(key=lambda x: x["score"], reverse=True)
    engine.last_pitch_candidates = list(pitch_candidates)
    if not pitch_candidates:
        return None

    # Refinamento ISMCTS / MCTS quando há múltiplas escolhas de pitch
    if len(pitch_candidates) > 1 and engine.num_mcts_sims > 0:
        opp_hand = state.get("opponentHand", [])
        opp_hand_count = len(opp_hand) if isinstance(opp_hand, list) and len(opp_hand) > 0 else int(
            state.get("opponentHandCount", state.get("theirHandCount", 0))
        )
        if opp_hand_count > 0:
            use_single_tree = (
                getattr(engine, "model", None) is not None
                and hasattr(engine.model, "evaluate_decision")
                and hasattr(engine.ismcts, "search_single_tree_ismcts")
            )
            if use_single_tree:
                try:
                    best_idx, policy_dist, ismcts_log = engine.ismcts.search_single_tree_ismcts(
                        state=state,
                        legal_actions=pitch_candidates,
                        num_simulations=engine.num_mcts_sims,
                    )
                except Exception:
                    best_idx, policy_dist, ismcts_log = engine.ismcts.search_ismcts(
                        state=state,
                        legal_actions=pitch_candidates,
                        num_simulations=engine.num_mcts_sims,
                    )
            else:
                best_idx, policy_dist, ismcts_log = engine.ismcts.search_ismcts(
                    state=state,
                    legal_actions=pitch_candidates,
                    num_simulations=engine.num_mcts_sims,
                )
            engine.last_pitch_policy_dist = policy_dist
            engine.last_pitch_policy_k = getattr(engine.ismcts, "last_policy_k", None)
            engine.last_pitch_ismcts_log = ismcts_log
            try:
                engine.ismcts_logger.log(
                    ismcts_log=ismcts_log,
                    turn=int(state.get("turnNo", state.get("turn", 0))),
                    phase="PITCH",
                )
            except Exception:
                pass
            chosen = pitch_candidates[best_idx]
            return chosen["idx"], chosen["name"], chosen["mode"], chosen["card_id"]
        else:
            best_idx, policy_dist = engine.mcts.search(
                state=state,
                legal_actions=pitch_candidates,
                num_simulations=engine.num_mcts_sims,
            )
            engine.last_pitch_policy_dist = policy_dist
            engine.last_pitch_policy_k = getattr(engine.mcts, "last_policy_k", None)
            chosen = pitch_candidates[best_idx]
            return chosen["idx"], chosen["name"], chosen["mode"], chosen["card_id"]

    try:
        import numpy as np
        from ai.env.decision import build_decision
        dec = build_decision(state, pitch_candidates, phase="P", player_id=getattr(engine, "player_id", 1), include_pass=False)
        t_probs = dec.teacher_policy_distribution()
        k_len = len(pitch_candidates)
        pol_k = np.zeros(k_len, dtype=np.float32)
        if len(t_probs) > 0:
            n_t = min(k_len, len(t_probs))
            pol_k[:n_t] = 0.5 * t_probs[:n_t]
            pol_k[0] += 0.5
        else:
            pol_k[0] = 1.0
        sk = float(pol_k.sum())
        if sk > 1e-8:
            pol_k /= sk
        engine.last_pitch_policy_k = pol_k
        pol_32 = np.zeros(32, dtype=np.float32)
        n_32 = min(32, k_len)
        pol_32[:n_32] = pol_k[:n_32]
        engine.last_pitch_policy_dist = pol_32
    except Exception:
        pass
    best = pitch_candidates[0]
    return best["idx"], best["name"], best["mode"], best["card_id"]
