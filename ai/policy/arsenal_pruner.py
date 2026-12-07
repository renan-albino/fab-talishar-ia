"""
ai/policy/arsenal_pruner.py
===========================
Módulo de poda e seleção de cartas para o Arsenal (Regra Oficial: Proibido Pitch do Arsenal).
"""

from typing import Optional, Tuple, Any

from .constants import _get_cards_db



def select_arsenal_card(engine: Any, state: dict) -> Optional[Tuple[str, str]]:
    """
    Seleciona a melhor carta para colocar no Arsenal no fim do turno.

    Regra Oficial de FaB (CR 3.1.5): Cartas no Arsenal NÃO podem ser dadas pitch.
    Portanto, colocar cartas de recurso (R), gemas ou pitch puro no Arsenal tranca o slot.
    Se nenhuma carta for taticamente vantajosa ou todas forem recursos, retorna None (passar).
    """
    engine.last_arsenal_policy_dist = None
    engine.last_arsenal_policy_k = None
    engine.last_arsenal_candidates = []
    engine.last_arsenal_chosen_slot_idx = 0
    hand = state.get("playerHand", [])
    if not hand:
        return None

    # ── 0. Verificação de Ocupação do Arsenal ──
    # Se o arsenal já estiver cheio (geralmente 1 carta, ou 2 se equipado com New Horizon), não podemos arsenalar mais.
    arsenal = state.get("playerArsenal") or state.get("playerArse") or []
    arsenal_capacity = 1
    equip = state.get("playerEquipment", [])
    for eq in equip:
        if isinstance(eq, dict):
            eq_name = str(eq.get("name") or eq.get("cardNumber") or "").lower()
            if "new_horizon" in eq_name:
                arsenal_capacity = 2
                break

    # Cada entrada no array que é um dicionário real de carta conta como ocupado
    occupied_slots = sum(1 for c in arsenal if isinstance(c, dict) and (c.get("name") or c.get("cardNumber")))
    if occupied_slots >= arsenal_capacity:
        return None

    cards_db = _get_cards_db()
    valid_candidates = []

    for idx, c in enumerate(hand):
        info = engine.extract_card_info(c)
        c_name = info["name"].lower()
        c_id = info["actionDataOverride"] or info["name"]
        db_entry = cards_db.get(c_name, {})

        # 1. Filtro Global Universal: Recursos e Gemas são ESTRITAMENTE PROIBIDOS no Arsenal para qualquer herói!
        from ai.hero_strategies import is_resource_or_gem_card
        if is_resource_or_gem_card(c_name, info, db_entry):
            continue

        # 2. Avaliação polimórfica via HeroStrategy (com desvalorização estrita de cartas de bloco não-DR)
        score = engine.strategy.evaluate_arsenal_card(info, db_entry)

        # Só considera cartas com score positivo (vantajosas de verdade para o próximo turno)
        if score > 0:
            valid_candidates.append({
                "type": "arsenal",
                "idx": idx,
                "slot_idx": idx,
                "name": info["name"],
                "card_id": c_id,
                "mode": 4,
                "score": float(score),
            })

    if not valid_candidates:
        # ── 2. Modo Cavar (Digging Mode) Dinâmico pelo Intelecto (CR 4.3.2, CR 4.4.3f) ───
        # Se nenhuma carta atingiu score > 0 e a mão atingiu o limiar de cavar:
        # Se não colocarmos nada no Arsenal, o jogador compra poucas ou nenhuma carta no End of Turn
        # e continua travado com recursos. Então, deve-se arsenalar 1 carta para cavar!
        hero_intellect = 4
        if hasattr(engine, "strategy") and hasattr(engine.strategy, "get_intellect"):
            try:
                hero_intellect = int(engine.strategy.get_intellect(state))
            except Exception:
                hero_intellect = 4
        elif hasattr(engine, "strategy") and hasattr(engine.strategy, "intellect"):
            hero_intellect = int(getattr(engine.strategy, "intellect", 4))
        else:
            hero_intellect = int(state.get("playerIntellect", state.get("intellect", 4)))

        if "playerIntellect" in state:
            hero_intellect = int(state["playerIntellect"])
        elif "intellect" in state:
            hero_intellect = int(state["intellect"])

        digging_min_cards = max(2, hero_intellect - 1)
        if len(hand) >= digging_min_cards:
            dig_candidates = []
            for idx, c in enumerate(hand):
                info = engine.extract_card_info(c)
                c_name = info["name"].lower()
                c_id = info["actionDataOverride"] or info["name"]
                db_entry = cards_db.get(c_name, {})

                # Gemas puras lendárias são a última opção possível (pois não têm ação jogável)
                is_pure_gem = "gem" in (db_entry.get("subtype", "")).lower() or any(
                    k in c_name for k in ["heart_of_fyendal", "eye_of_ophidia", "grandeur_of_valahai", "arknight_shard"]
                )

                # Priorização para Cavar:
                # 1. Prefere cartas de ação que possam ser jogadas no próximo turno para limpar o Arsenal
                # 2. Cartas com poder de ataque maior ganham preferência
                # 3. Cartas de menor custo ganham preferência
                # 4. Gemas puras sofrem forte penalidade (-100.0)
                dig_score = float(info.get("power", 0)) * 3.0
                card_type = (db_entry.get("type", "") or info.get("type", "")).upper()
                if "A" in card_type or info.get("action", 0) > 0:
                    dig_score += 10.0
                if info.get("cost", 0) == 0:
                    dig_score += 2.0
                if is_pure_gem:
                    dig_score -= 100.0

                dig_candidates.append({
                    "type": "arsenal",
                    "idx": idx,
                    "slot_idx": idx,
                    "name": info["name"],
                    "card_id": c_id,
                    "mode": 4,
                    "score": float(dig_score),
                })

            if dig_candidates:
                dig_candidates.sort(key=lambda x: x["score"], reverse=True)
                engine.last_arsenal_candidates = list(dig_candidates)
                best_dig = dig_candidates[0]
                engine.last_arsenal_chosen_slot_idx = best_dig["slot_idx"]
                return best_dig["name"], best_dig["card_id"]

        # Se tem 1 ou 2 recursos na mão, NÃO ARSENALA:
        # Mantém para pitch no próximo turno e compra cartas até o intelecto normalmente
        return None

    ars_dicts = sorted(valid_candidates, key=lambda x: x["score"], reverse=True)
    engine.last_arsenal_candidates = list(ars_dicts)
    if len(ars_dicts) > 1 and getattr(engine, "num_mcts_sims", 0) > 0 and getattr(engine, "model", None) is not None:
        try:
            import numpy as np
            from ai.env.decision import build_decision
            decision = build_decision(state, ars_dicts, phase="ARS", player_id=getattr(engine, "player_id", 1))
            if hasattr(engine.model, "evaluate_decision"):
                try:
                    eval_res = engine.model.evaluate_decision(decision, str(getattr(engine, "device", "cpu")))
                except TypeError:
                    eval_res = engine.model.evaluate_decision(decision)
                probs = np.asarray(eval_res[0] if isinstance(eval_res, tuple) else eval_res, dtype=np.float32).reshape(-1)
                for c_i, item in enumerate(ars_dicts):
                    if c_i < len(probs):
                        item["score"] += float(probs[c_i]) * 10.0
                k = len(ars_dicts)
                pol_k = np.zeros(k, dtype=np.float32)
                n_p = min(k, len(probs))
                pol_k[:n_p] = probs[:n_p]
                sk = float(pol_k.sum())
                if sk > 1e-8:
                    pol_k /= sk
                engine.last_arsenal_policy_k = pol_k
                pol_32 = np.zeros(32, dtype=np.float32)
                pol_32[:min(32, len(probs))] = probs[:32]
                s = float(pol_32.sum())
                if s > 1e-8:
                    pol_32 /= s
                engine.last_arsenal_policy_dist = pol_32
        except Exception:
            pass

    best = max(ars_dicts, key=lambda x: x["score"])
    engine.last_arsenal_chosen_slot_idx = best["slot_idx"]
    return best["name"], best["card_id"]
