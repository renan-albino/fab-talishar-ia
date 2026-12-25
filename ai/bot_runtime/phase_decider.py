import time
from ai.chat_badges import format_attack_chat_message


def _record_phase_trajectory_step(
    client,
    state: dict,
    phase: str,
    chosen_name: str,
    chosen_mode: int,
    chosen_slot_idx: int = 0,
    candidates: list = None,
    policy_dist=None,
    ismcts_log: dict = None,
    policy_k=None,
) -> float:
    """
    Registra um passo de decisão na trajetória Sim2Real em qualquer fase (M, B, P, A/D/INSTANT, ARS),
    suavizando o alvo de política com a distribuição do Professor (`decision.teacher_policy_distribution()`)
    quando `policy_dist` for None para evitar colapso de máscara one-hot (Bug B1), e alimenta
    `client.decision_audit_log` quando disponível.
    """
    board_eval = 0.0
    if hasattr(client, "evaluate_board_state"):
        try:
            board_eval = float(client.evaluate_board_state(state))
        except Exception:
            board_eval = 0.0

    try:
        import numpy as np
        from ai.model import FaBPolicyValueNetwork
        from ai.env.decision import build_decision, ACT_PASS

        player_id = int(getattr(client, "player_id", 1) or 1)
        state_vec = FaBPolicyValueNetwork.extract_state_vector(state)
        decision = build_decision(state, candidates=candidates, phase=phase, player_id=player_id)
        k = min(32, len(decision.legal_actions))
        teacher_probs = decision.teacher_policy_distribution()

        chosen_act_idx = 0
        c_name_low = str(chosen_name or "").lower()
        is_pass = chosen_mode in (99, 100, 101, 31) or c_name_low in ("pass", "pass_block", "pass_priority", "no_block")
        matched = False
        for a_i, act in enumerate(decision.legal_actions[:32]):
            if is_pass and act.kind == ACT_PASS:
                chosen_act_idx = a_i
                matched = True
                break
            a_slot = int(act.payload.get("slot_idx", act.payload.get("idx", -1)) if isinstance(act.payload, dict) else -1)
            if act.name.lower() == c_name_low and a_slot == int(chosen_slot_idx):
                chosen_act_idx = a_i
                matched = True
                break
        if not matched:
            for a_i, act in enumerate(decision.legal_actions[:32]):
                if act.name.lower() == c_name_low:
                    chosen_act_idx = a_i
                    matched = True
                    break
        if not matched and k > 0:
            chosen_act_idx = min(max(0, int(chosen_slot_idx)), k - 1)

        pol_dist = np.zeros(32, dtype=np.float32)
        aligned_pk = None
        if policy_k is not None and k > 0:
            pk_raw = np.asarray(policy_k, dtype=np.float32).reshape(-1)
            if len(pk_raw) > 0:
                if len(pk_raw) == k:
                    aligned_pk = pk_raw.copy()
                elif isinstance(candidates, list) and candidates and len(pk_raw) >= len(candidates):
                    aligned_pk = np.zeros(k, dtype=np.float32)
                    for c_i, cand in enumerate(candidates):
                        c_nm = str(cand.get("name", "") if isinstance(cand, dict) else (cand[2] if isinstance(cand, (list, tuple)) and len(cand) > 2 else "")).lower()
                        c_sl = int(cand.get("slot_idx", cand.get("idx", -1)) if isinstance(cand, dict) else (cand[0] if isinstance(cand, (list, tuple)) and cand else -1))
                        t_idx = next(
                            (a_i for a_i, act in enumerate(decision.legal_actions[:k])
                             if act.name.lower() == c_nm and int((act.payload or {}).get("slot_idx", (act.payload or {}).get("idx", -1))) == c_sl),
                            next((a_i for a_i, act in enumerate(decision.legal_actions[:k]) if act.name.lower() == c_nm), None),
                        )
                        if t_idx is not None:
                            aligned_pk[t_idx] += float(pk_raw[c_i])
                    if len(pk_raw) > len(candidates):
                        pass_idx = next((a_i for a_i, act in enumerate(decision.legal_actions[:k]) if act.kind == ACT_PASS), None)
                        if pass_idx is not None:
                            aligned_pk[pass_idx] += float(pk_raw[len(candidates)])
                if aligned_pk is not None:
                    s_pk = float(aligned_pk.sum())
                    if s_pk > 1e-8:
                        aligned_pk /= s_pk
                        pol_dist[:k] = aligned_pk[:k]
                    else:
                        aligned_pk = None

        if aligned_pk is None:
            if policy_dist is None:
                if k > 0 and len(teacher_probs) >= k:
                    pol_dist[:k] = 0.5 * teacher_probs[:k]
                    pol_dist[min(chosen_act_idx, 31)] += 0.5
                else:
                    m_idx = min(max(0, int(chosen_slot_idx if chosen_mode == 27 else chosen_mode)), 31)
                    pol_dist[m_idx] = 1.0
            else:
                raw = np.asarray(policy_dist, dtype=np.float32).reshape(-1)
                pol_dist[:min(32, len(raw))] = raw[:32]
                if k > 1 and np.count_nonzero(pol_dist > 1e-6) <= 1 and len(teacher_probs) >= k:
                    pol_dist[:k] = 0.5 * pol_dist[:k] + 0.5 * teacher_probs[:k]
                s = float(pol_dist.sum())
                if s > 1e-8:
                    pol_dist /= s
                elif k > 0 and len(teacher_probs) >= k:
                    pol_dist[:k] = 0.5 * teacher_probs[:k]
                    pol_dist[min(chosen_act_idx, 31)] += 0.5
            aligned_pk = pol_dist[:k].copy()

        if hasattr(client, "trajectory") and isinstance(getattr(client, "trajectory", None), list):
            from ai.experience_collector import Sim2RealStep
            client.trajectory.append(Sim2RealStep((state_vec, pol_dist, getattr(client, "player_id", 1), board_eval), decision=decision, policy_k=aligned_pk))

        if hasattr(client, "decision_audit_log") and isinstance(getattr(client, "decision_audit_log", None), list):
            turn_num = int(state.get("turnNo", state.get("currentTurn", state.get("turn", 1))) or 1)
            client.decision_audit_log.append({
                "step_index": max(0, len(getattr(client, "trajectory", [])) - 1),
                "turn": turn_num,
                "phase": str(phase),
                "chosen_action": str(chosen_name),
                "chosen_mode": int(chosen_mode),
                "chosen_slot_idx": int(chosen_slot_idx),
                "board_eval": board_eval,
                "candidates": [
                    {
                        "name": a.name,
                        "kind": int(a.kind),
                        "token_idx": int(a.token_idx),
                        "teacher_score": round(float(a.teacher_score), 3),
                    }
                    for a in decision.legal_actions
                ],
                "ismcts_log": ismcts_log,
            })
    except Exception:
        pass

    return board_eval

def should_play_defensive_instant(client, state: dict, card_item: dict, c_info: dict, is_defending: bool) -> tuple:
    """
    Avalia adaptativamente se um Instant/Aura deve ser jogado no turno do oponente (defesa).
    Retorna (deve_jogar: bool, motivo: str).
    """
    if not is_defending:
        return True, "Turno Ofensivo"

    c_name = str(card_item.get("cardNumber", "")).lower()
    c_subtype = str(card_item.get("subtype", "")).lower()
    cards_db = getattr(client.policy_engine, "cards_db", {}) or {}
    c_db = cards_db.get(c_name, {})
    c_text = str(c_db.get("text", "")).lower()

    # 1. Defesa / Prevenção / Vida / Ward (Sempre Válido)
    is_damage_prevention_or_life = (
        any(k in c_name for k in ["sigil_of_solace", "oasis_respite", "shelter_from_the_storm", "peace_of_mind"])
        or any(k in c_text for k in ["prevent", "gain", "life", "ward", "arcane barrier"])
    )
    if is_damage_prevention_or_life:
        return True, "Prevenção/Vida Defensiva"

    # 2. Análise da Ameaça do Ataque Adversário (On-Hits Destrutivos)
    active_chain = state.get("activeChainLink") or {}
    atk_card = active_chain.get("attackingCard") or {}
    atk_name = str(atk_card.get("cardNumber") or active_chain.get("cardNumber", "")).lower()
    atk_text = str(atk_card.get("text") or active_chain.get("text", "")).lower()

    opp_power = int(active_chain.get("totalPower", state.get("combatChainPower", 0)))
    total_def = int(active_chain.get("totalDefense", 0))
    eff_opp_power = max(0, opp_power - total_def)

    has_hand_threat = any(k in (atk_name + " " + atk_text) for k in [
        "command_and_conquer", "pummel", "leave_no_witnesses", "eradicate",
        "shake_down", "wreck_havoc", "humble", "righteous_cleansing", "discard",
        "banish", "destroy", "bloodrot"
    ])

    # Se o ataque tem ameaça destrutiva e vai romper o bloqueio:
    # Ativar o Instant salva a carta de ser perdida de graça!
    if has_hand_threat and eff_opp_power > 0:
        return True, f"Evasão de On-Hit (Salvando carta contra {atk_name or 'ataque'})"

    # 3. Setup de Valor Persistente para o Próximo Turno
    creates_persistent_token = any(k in (c_name + " " + c_text) for k in [
        "wager agility", "wager might", "wager vigor", "wager gold",
        "agility token", "might token", "vigor token", "gold token", "quicken"
    ])
    is_persistent_aura = "aura" in c_subtype and "destroy" not in c_text and "end of turn" not in c_text

    if creates_persistent_token or is_persistent_aura:
        my_hp = int(state.get("playerHealth", 20))
        model = getattr(getattr(client, "policy_engine", None), "model", None)
        if model is not None:
            try:
                from ai.model import FaBPolicyValueNetwork
                state_vec = FaBPolicyValueNetwork.extract_state_vector(state)
                _, val = model.predict_state(state_vec, str(client.policy_engine.device))
                if val > -0.6 and eff_opp_power < my_hp - 2:
                    return True, f"Setup Persistente Validado pela Rede Neural (Val: {val:.2f})"
            except Exception:
                pass
        if eff_opp_power < my_hp - 2:
            return True, "Setup Persistente para Próximo Turno"

    # 4. Poda de Buffs Efêmeros de Ataque que expiram 'este turno'
    is_ephemeral_buff = any(k in (c_name + " " + c_text) for k in [
        "next attack", "this turn", "+1", "+2", "+3", "go again", "buff",
        "slap_happy", "tension_in_the_air", "edge_of_their_seats", "act_of_glory",
        "astral_bridge", "thunderous_retort", "lightning_press", "second_strike"
    ])
    if is_ephemeral_buff:
        return False, "Buff efêmero sem ataque próprio no turno do oponente"

    return False, "Instant sem valor tático imediato na defesa"

def handle_pitch_phase(client, state: dict, turn_phase: str, prompt_buttons: list, unpayable_set: set) -> bool:
    """Gerencia a fase de pitch: PDECK, seleção ótima via policy_engine ou cancelamento seguro (mode 10000)."""
    if turn_phase not in ("P", "PDECK", "PAYGOLDORPITCH", "CHOOSEHANDCANCEL"):
        return False

    if turn_phase == "PDECK":
        pitch = state.get("playerPitch", [])
        pitch_card = "0"
        if pitch:
            p0 = pitch[0]
            pitch_card = p0.get("cardNumber", p0.get("cardID", "0")) if isinstance(p0, dict) else str(p0)
        client.log(f"[AÇÃO JOGADOR {client.player_id}] Bottom do Pitch (PDECK -> {pitch_card})")
        client.send_action(mode=6, card_id=str(pitch_card), button_input=str(pitch_card))
        time.sleep(0.002)
        return True

    target_cost = 1
    if hasattr(client, "last_attempted_play") and client.last_attempted_play:
        info = client.policy_engine.extract_card_info({"cardNumber": client.last_attempted_play})
        target_cost = info.get("cost", 1)

    pitch_choice = client.policy_engine.select_best_pitch_card(state, target_cost=target_cost)
    if pitch_choice:
        p_idx, p_name, p_mode, p_id = pitch_choice
        _record_phase_trajectory_step(
            client,
            state,
            phase="P",
            chosen_name=p_name,
            chosen_mode=p_mode,
            chosen_slot_idx=p_idx,
            candidates=getattr(client.policy_engine, "last_pitch_candidates", None),
            policy_dist=getattr(client.policy_engine, "last_pitch_policy_dist", None),
            ismcts_log=getattr(client.policy_engine, "last_pitch_ismcts_log", None),
            policy_k=getattr(client.policy_engine, "last_pitch_policy_k", None),
        )
        client.log(f"[AÇÃO JOGADOR {client.player_id}] Pitch Tático -> {p_name} (Index: {p_idx})")
        client.send_action(mode=p_mode, card_id=p_id, button_input=p_name)
        time.sleep(0.002)
        return True

    if hasattr(client, "last_attempted_play") and client.last_attempted_play:
        unpayable_set.add(client.last_attempted_play)

    cancel_btn = None
    if prompt_buttons:
        for b in prompt_buttons:
            cap = str(b.get("caption", "")).lower()
            if "cancel" in cap or b.get("mode") == 10000:
                cancel_btn = b
                break

    if cancel_btn:
        client.log(f"[AÇÃO JOGADOR {client.player_id}] Botão Pitch/Cancel -> {cancel_btn.get('caption')} (Mode {cancel_btn.get('mode')})")
        client.send_action(mode=cancel_btn.get("mode", 10000), button_input=str(cancel_btn.get("buttonInput", "")))
        time.sleep(0.002)
        return True

    client.log(f"[AÇÃO JOGADOR {client.player_id}] Sem cartas para pitch -> Cancelar (Mode 10000)")
    client.send_action(mode=10000, button_input="")
    time.sleep(0.002)
    return True

def handle_block_phase(client, state: dict, turn_num: int, prompt_buttons: list) -> bool:
    """Gerencia a fase de defesa / bloqueio (B), telemetria de plano, equipamentos e passagem."""
    tp_raw = state.get("turnPhase", "M")
    turn_phase = str(tp_raw.get("turnPhase", "M")) if isinstance(tp_raw, dict) else str(tp_raw or "M")
    if turn_phase != "B":
        return False

    chain_desc = client.get_combat_chain_desc(state)
    if chain_desc and getattr(client, "last_logged_combat_attack", None) != (turn_num, chain_desc):
        client.last_logged_combat_attack = (turn_num, chain_desc)
        client.opp_attacks_count += 1
        client.blocks_declared_count = 0
        client.declared_blocks_link = set()
        client.hand_blocks_declared = 0
        client.log(f"[COMBAT CHAIN] ⚔️ Ataque em Andamento: {chain_desc}")

    if not hasattr(client, "declared_blocks_link"):
        client.declared_blocks_link = set()
    if not hasattr(client, "hand_blocks_declared"):
        client.hand_blocks_declared = 0

    # ── Telemetria de Plano de Turno e Pivot ───────────────
    current_plan = client.policy_engine.strategy.analyze_turn_plan(state)
    if getattr(client, "last_logged_def_plan", None) != (turn_num, current_plan.plan_type):
        client.last_logged_def_plan = (turn_num, current_plan.plan_type)
        plan_badge = f"<b>[Turno {turn_num}] 🎯 Plano de Defesa</b> -> <b>{current_plan.plan_type}</b> ({current_plan.reason})"
        client.send_chat_log(plan_badge, highlight=True, bg_color="#0f172a", text_color="#38bdf8")
        client.log(f"[PLANO DE DEFESA] 🎯 Estratégia: {current_plan.plan_type} - {current_plan.reason}")

    from ai.common.schemas import clean_int_value
    active_chain = state.get("activeChainLink") or {}
    opp_power = int(active_chain.get("totalPower", state.get("combatChainPower", 0))) if isinstance(active_chain, dict) else 0
    already_blocking = clean_int_value(active_chain.get("totalDefense", 0)) if isinstance(active_chain, dict) else 0
    eff_opp_power = max(0, opp_power - already_blocking)
    
    # Inject into state so defense_pruner sees the reduced power
    if isinstance(state.get("activeChainLink"), dict):
        state["activeChainLink"]["totalPower"] = eff_opp_power
    state["combatChainPower"] = eff_opp_power

    chosen_blocks = client.policy_engine.select_defense_blocks(state)
    unblocked = [b for b in chosen_blocks if (b[3], str(b[1])) not in client.declared_blocks_link]
    if unblocked:
        b_idx, b_id, b_name, b_action = unblocked[0]
        if b_action != 27 or not str(b_id).isdigit():
            client.declared_blocks_link.add((b_action, str(b_id)))
        client.blocks_declared_count += 1
        equip_names = {str(eq.get("cardNumber", "")).lower() for eq in state.get("playerEquipment", []) if isinstance(eq, dict)}
        arsenal_names = {
            str(a.get("cardNumber", "")).lower()
            for a in (state.get("playerArsenal") or state.get("playerArse") or [])
            if isinstance(a, dict)
        }
        b_name_low = str(b_name).lower()
        if b_action == 27 and b_name_low not in equip_names and b_name_low not in arsenal_names:
            client.hand_blocks_declared += 1
        if hasattr(client, "equipment_tracker"):
            if b_name_low in equip_names:
                client.equipment_tracker.track_block(
                    hero=client.hero_name,
                    eq_name=b_name,
                    turn=turn_num,
                )
        _record_phase_trajectory_step(
            client,
            state,
            phase="B",
            chosen_name=b_name,
            chosen_mode=b_action,
            chosen_slot_idx=b_idx,
            candidates=getattr(client.policy_engine, "last_defense_candidates", None),
            policy_dist=getattr(client.policy_engine, "last_defense_policy_dist", None),
            ismcts_log=getattr(client.policy_engine, "last_defense_ismcts_log", None),
            policy_k=getattr(client.policy_engine, "last_defense_policy_k", None),
        )
        chat_msg = f"<b>[Turno {turn_num}] 🛡️ Bloqueio Tático</b> -> <b>{b_name}</b> (Defesa Otimizada)"
        client.send_chat_log(chat_msg, highlight=True, bg_color="#1e1b4b", text_color="#c084fc")
        client.log(f"[AÇÃO JOGADOR {client.player_id}] Bloqueio Tático -> {b_name} (ID: {b_id}, Mode: {b_action})")
        client.send_action(mode=b_action, card_id=str(b_id), button_input=b_name)
        time.sleep(0.002)
        return True

    client.declared_blocks_link = set()
    pass_btn = None
    if prompt_buttons:
        for b in prompt_buttons:
            cap = str(b.get("caption", "")).lower()
            if ("pass" in cap or b.get("mode") in (99, 101)) and "undo" not in cap:
                pass_btn = b
                break

    pass_mode = pass_btn.get("mode", 99) if pass_btn else 99
    _record_phase_trajectory_step(
        client,
        state,
        phase="B",
        chosen_name="pass_block",
        chosen_mode=pass_mode,
        chosen_slot_idx=0,
        candidates=getattr(client.policy_engine, "last_defense_candidates", None),
        policy_dist=None,
        ismcts_log=getattr(client.policy_engine, "last_defense_ismcts_log", None),
        policy_k=None,
    )
    if pass_btn:
        client.log(f"[AÇÃO JOGADOR {client.player_id}] Passou Bloqueio ({pass_btn.get('caption', 'Pass')})")
        client.send_action(mode=pass_mode, button_input=str(pass_btn.get("buttonInput", "")))
    else:
        client.log(f"[AÇÃO JOGADOR {client.player_id}] Passou Bloqueio (Mode 99)")
        client.send_action(mode=99, button_input="")
    time.sleep(0.002)
    return True

def handle_reaction_phase(client, state: dict, turn_num: int, turn_phase: str, prompt_buttons: list, unpayable_set: set) -> bool:
    """Gerencia reações de ataque/defesa/instants da mão e equipamentos com podas heurísticas."""
    if turn_phase not in ("A", "D", "INSTANT"):
        return False

    turn_player = state.get("turnPlayer", 1)
    is_defending = (turn_player != client.player_id)
    is_attacking = (turn_player == client.player_id)

    chain_desc = client.get_combat_chain_desc(state)
    if is_defending and chain_desc and getattr(client, "last_logged_combat_attack", None) != (turn_num, chain_desc):
        client.last_logged_combat_attack = (turn_num, chain_desc)
        client.log(f"[COMBAT CHAIN] ⚔️ Ataque em Andamento: {chain_desc}")

    hand = state.get("playerHand", [])
    active_chain = state.get("activeChainLink") or {}

    if not hasattr(client, "reaction_attempts"):
        client.reaction_attempts = {}

    # Reset reaction_attempts quando um novo chain link começa (novo ataque na cadeia)
    current_chain_id = str(active_chain.get("cardNumber", "")) + str(active_chain.get("uniqueID", ""))
    if not hasattr(client, "_last_chain_link_id"):
        client._last_chain_link_id = ""
    if current_chain_id and current_chain_id != client._last_chain_link_id:
        client.reaction_attempts = {}
        client._last_chain_link_id = current_chain_id
    incoming_text = str(active_chain.get("text", "")).lower()
    incoming_name = str(active_chain.get("cardNumber", "")).lower()

    # Dominate (CR 7.4.2a, CR 8.3.4b): Não pode ser defendido por mais de 1 carta da mão
    has_dominate = False
    if hasattr(client, "policy_engine") and hasattr(client.policy_engine, "arena_ctx"):
        has_dominate = getattr(client.policy_engine.arena_ctx, "has_active_dominate", False)
    if not has_dominate:
        has_dominate = bool(
            active_chain.get("dominate")
            or active_chain.get("hasDominate")
            or state.get("dominate")
            or state.get("hasDominate")
            or "dominate" in incoming_text
            or "dominate" in incoming_name
            or "dominate" in str(active_chain.get("keywords", [])).lower()
        )

    # Verifica se já houve defesa com carta da mão neste elo de combate (CR 7.4.2a, CR 8.3.4b)
    _hbd = getattr(client, "hand_blocks_declared", None)
    _bdc = getattr(client, "blocks_declared_count", 0)
    hand_defended = (_hbd >= 1) if isinstance(_hbd, int) else (isinstance(_bdc, int) and _bdc >= 1)
    if not hand_defended:
        combat_chain_cards = state.get("combatChain") or active_chain.get("reactions") or []
        equip_names = {str(eq.get("cardNumber", "")).lower() for eq in state.get("playerEquipment", []) if isinstance(eq, dict)}
        for ch_card in combat_chain_cards:
            if isinstance(ch_card, dict):
                ctrl = ch_card.get("controller", client.player_id)
                if str(ctrl) == str(client.player_id):
                    c_name_link = str(ch_card.get("cardNumber", "")).lower()
                    is_eq = c_name_link in equip_names or ch_card.get("slot") or ch_card.get("is_equipment")
                    is_ars = ch_card.get("from_arsenal") or ch_card.get("is_arsenal") or ch_card.get("zone") == "ARS"
                    if not is_eq and not is_ars:
                        hand_defended = True
                        break

    reaction_candidates = []

    # 6a. Reações / Instantâneos via Mão
    for idx, c in enumerate(hand):
        c_action = c.get("action", 0)
        c_name = c.get("cardNumber", "")
        
        attempts = client.reaction_attempts.get(c_name, 0)
        if attempts >= 2:
            unpayable_set.add(c_name)
            
        if c_action > 0 and c_name not in unpayable_set:
            c_low = str(c_name).lower()
            cards_db = getattr(client.policy_engine, "cards_db", {}) or {}
            db_entry = cards_db.get(c_low, {})
            if not db_entry:
                db_entry = cards_db.get(c_low.replace(" ", "_").replace("-", "_"), {})
            c_type = str(c.get("type") or db_entry.get("type", "")).upper()
            c_subtype = str(c.get("subtype") or db_entry.get("subtype", "")).lower()

            is_dr = (
                c_type in ("DR", "DEFENSE REACTION")
                or "defense reaction" in c_subtype
                or "defense reaction" in c_type.lower()
                or any(k in c_low for k in ["sink_below", "fate_foreseen", "staunch_response", "unmovable", "shelter", "take_cover", "rootbound"])
            )
            is_instant = (
                c_type in ("I", "INSTANT")
                or "instant" in c_subtype
                or "instant" in c_type.lower()
            )
            is_ar = (
                c_type in ("AR", "ATTACK REACTION")
                or "attack reaction" in c_subtype
                or "attack reaction" in c_type.lower()
                or any(k in c_low for k in ["razor_reflex", "ironsong_response", "pummel"])
            )

            if is_defending and not (is_dr or is_instant):
                continue
            if is_attacking and not (is_ar or is_instant):
                continue

            # ── Regra Dominate (CR 7.4.2a, CR 8.3.4b) ──
            # Se o ataque tem Dominate e já houve defesa com carta da mão, NÃO permite jogar Defense Reaction da mão!
            if is_defending and has_dominate and hand_defended and is_dr:
                client.log(f"[DOMINATE] ⚠️ Bloqueado jogar Defense Reaction da mão ({c_name}) sob Dominate.")
                continue

            info = client.policy_engine.extract_card_info(c)

            # ── Poda Adaptativa / Neural de Instants na Defesa ──
            if is_defending and is_instant:
                should_play, reason = should_play_defensive_instant(client, state, c, info, is_defending)
                if not should_play:
                    continue
            floating_res, total_res = client.policy_engine.calculate_available_resources(state)
            remaining_pitch = total_res - info["pitch"]
            if remaining_pitch >= info["cost"]:
                c_id = c.get("actionDataOverride", str(idx))
                if c_action == 27:
                    c_id = str(idx)
                reaction_candidates.append({
                    "type": "reaction",
                    "slot_idx": idx,
                    "idx": idx,
                    "name": c_name,
                    "card_id": str(c_id),
                    "mode": c_action,
                    "score": 10.0,
                    "_attempts": attempts,
                    "_chat": f"<b>[Turno {turn_num}] ⚡ Reação Tática</b> -> <b>{c_name}</b> (Modo {c_action})",
                    "_log": f"[AÇÃO JOGADOR {client.player_id}] Jogou Reação/Instant (Mão) -> {c_name}",
                })

    # 6b. Reações / Instantâneos via Arsenal (CR 7.4.2d, CR 7.5b)
    # Cartas de Defense Reaction e Instant no Arsenal podem ser jogadas legalmente, inclusive sob Dominate!
    arsenal = state.get("playerArsenal") or state.get("playerArse") or []
    for ars_idx, c in enumerate(arsenal):
        if not isinstance(c, dict):
            continue
        c_action = c.get("action")
        # Se action for explicitamente 0, carta não é jogável pelo Talishar
        if c_action == 0:
            continue
        effective_action = c_action if (c_action is not None and c_action > 0) else 5
        c_name = c.get("cardNumber", "")
        c_low = str(c_name).lower()

        attempts = client.reaction_attempts.get(c_name, 0)
        if attempts >= 2:
            unpayable_set.add(c_name)

        if c_name in unpayable_set:
            continue

        cards_db = getattr(client.policy_engine, "cards_db", {}) or {}
        db_entry = cards_db.get(c_low, {})
        if not db_entry:
            db_entry = cards_db.get(c_low.replace(" ", "_").replace("-", "_"), {})
        c_type = str(c.get("type") or db_entry.get("type", "")).upper()
        c_subtype = str(c.get("subtype") or db_entry.get("subtype", "")).lower()

        is_dr = (
            c_type in ("DR", "DEFENSE REACTION")
            or "defense reaction" in c_subtype
            or "defense reaction" in c_type.lower()
            or any(k in c_low for k in ["sink_below", "fate_foreseen", "staunch_response", "unmovable", "shelter", "take_cover", "rootbound"])
        )
        is_instant = (
            c_type in ("I", "INSTANT")
            or "instant" in c_subtype
            or "instant" in c_type.lower()
        )
        is_ar = (
            c_type in ("AR", "ATTACK REACTION")
            or "attack reaction" in c_subtype
            or "attack reaction" in c_type.lower()
            or any(k in c_low for k in ["razor_reflex", "ironsong_response", "pummel"])
        )

        info = client.policy_engine.extract_card_info(c)
        if is_defending:
            if not (is_dr or is_instant):
                continue
            if is_instant:
                should_play, reason = should_play_defensive_instant(client, state, c, info, is_defending)
                if not should_play:
                    continue
        elif is_attacking:
            if not (is_ar or is_instant):
                continue
        floating_res, total_res = client.policy_engine.calculate_available_resources(state)
        # Cartas do Arsenal não contam para pitch da mão; todos os recursos totais estão disponíveis
        if total_res >= info["cost"]:
            c_id = c.get("actionDataOverride") or str(c.get("uniqueID", ars_idx))
            if effective_action == 5:
                c_id = c.get("actionDataOverride") or str(ars_idx)
            reaction_candidates.append({
                "type": "arsenal_reaction",
                "slot_idx": ars_idx,
                "idx": ars_idx,
                "name": c_name,
                "card_id": str(c_id),
                "mode": effective_action,
                "score": 10.0,
                "_attempts": attempts,
                "_chat": f"<b>[Turno {turn_num}] ⚡ Reação de Arsenal</b> -> <b>{c_name}</b> (Modo {effective_action})",
                "_log": f"[AÇÃO JOGADOR {client.player_id}] Jogou Reação/Instant (Arsenal) -> {c_name} (ID: {c_id}, Modo: {effective_action})",
            })

    # 6c. Reações / Instantâneos via Equipamentos (Snapdragon Scalers, Boots of Omniward, etc.)
    equip = state.get("playerEquipment", [])
    opp_power = int(active_chain.get("totalPower", state.get("combatChainPower", 0)))
    arcane_dmg = int(state.get("arcaneDamage", 0) or 0)
    my_hp = int(state.get("playerHealth", 20))

    for eq_idx, eq in enumerate(equip):
        if not isinstance(eq, dict):
            continue
        eq_action = int(eq.get("action", 0))
        eq_name = str(eq.get("cardNumber", "")).lower()
        slot = str(eq.get("slot", "")).lower()
        if slot == "hero" or eq.get("isBroken") or eq.get("onChain"):
            continue

        attempts = client.reaction_attempts.get(eq_name, 0)
        if attempts >= 2:
            unpayable_set.add(eq_name)

        if eq_action > 0 and eq_name not in unpayable_set:
            raw_turn = state.get("turnNo") if "turnNo" in state else state.get("currentTurn")
            is_first_turn_of_game = bool(
                raw_turn is not None
                and int(raw_turn) <= 1
                and int(state.get("turnPlayer", 1)) != int(state.get("playerID", 2))
            )
            if is_first_turn_of_game and any(k in eq_name for k in ["boots_of_omni", "omniward", "flick_knives", "snapdragon"]):
                continue

            # ── Poda 1: Equipamentos de Prevenção / Defesa (Boots of Omniward, Ward, Barrier, Prevent) ──
            is_prevention_eq = any(k in eq_name for k in ["boots_of_omni", "omniward", "barrier", "ward", "prevent", "spellvoid", "nullrune", "quell"])
            if is_prevention_eq:
                # NUNCA ativar no vazio quando não há dano físico ou arcano sendo causado!
                if opp_power <= 0 and arcane_dmg <= 0:
                    continue
                # Se for nosso turno de ataque e não há dano arcano contra nós, não queima prevenção
                if is_attacking and arcane_dmg <= 0:
                    continue
                # Boots of Omniward é destruída ao ativar. Se HP alto e sem dano crítico/on-hit, poupar!
                if "omniward" in eq_name:
                    incoming_name = str(active_chain.get("cardNumber", "")).lower()
                    has_threat = any(oh in incoming_name for oh in ["command_and_conquer", "red_in_the_ledger", "snatch", "mask", "leave_no_witnesses", "crush"])
                    if my_hp > 15 and not has_threat and (my_hp - opp_power) > 10:
                        continue

            # ── Poda 2: Reações Ofensivas de Ataque (Snapdragon Scalers, Flick Knives) ──
            if "snapdragon_scalers" in eq_name:
                if not is_attacking:
                    continue
                # Se o ataque já possui go again, não gasta Snapdragon
                if active_chain.get("hasGoAgain") or active_chain.get("goAgain"):
                    continue
                # Se não há mais cartas ou ações em mãos, não desperdiça
                if not hand:
                    continue
            elif "flick_knives" in eq_name:
                if not is_attacking:
                    continue
                # Poda Sim2Real (CR 245 & Talishar REMOVEINDICESIFACTIVECHAINLINK):
                # Flick Knives exige uma adaga equipada funcional, não quebrada/arremessada (overlay=0)
                # e que NÃO seja a carta de ataque ativa no elo atual da cadeia de combate.
                from ai.policy.constants import _load_cards_db
                cards_db = getattr(client.policy_engine, "cards_db", None) or _load_cards_db() or {}
                equip_list = state.get("playerEquipment", [])
                atk_card_name = ""
                if active_chain:
                    atk_card = active_chain.get("attackingCard")
                    if isinstance(atk_card, dict):
                        atk_card_name = str(atk_card.get("cardNumber") or atk_card.get("name", "")).lower().strip()
                    if not atk_card_name:
                        atk_card_name = str(active_chain.get("cardNumber") or active_chain.get("name", "")).lower().strip()

                has_active_dagger = False
                for item in equip_list:
                    if not isinstance(item, dict):
                        continue
                    if (
                        item.get("status", 1) == 0
                        or item.get("broken", False)
                        or item.get("isBroken", False)
                        or item.get("destroyed", False)
                        or item.get("overlay", 0) == 1
                        or item.get("onChain", False)
                    ):
                        continue
                    c_id = str(item.get("cardNumber", "")).lower().strip()
                    c_name_val = str(item.get("name", "")).lower().strip()
                    # A adaga no elo ativo não pode ser alvo de Flick Knives!
                    if atk_card_name and (c_id == atk_card_name or c_name_val == atk_card_name):
                        continue
                    sub = str(item.get("subType", item.get("subtype", ""))).lower()
                    meta_sub = str(cards_db.get(c_id, {}).get("subtype", "")).lower() if cards_db else ""
                    if not meta_sub and cards_db:
                        meta_sub = str(cards_db.get(c_name_val, {}).get("subtype", "")).lower()
                    if "dagger" in sub or "dagger" in meta_sub or "dagger" in c_name_val or c_id in (
                        "spider's_bite", "spiders_bite", "harmonized_kodachi", "kunai_of_retribution",
                        "hunters_klaive", "nerve_scalpel", "orbitoclast", "scale_peeler",
                        "obsidian_fire_vein", "mark_of_the_huntsman", "claw_of_vynserakai"
                    ):
                        has_active_dagger = True
                        break
                if not has_active_dagger:
                    continue

            # ── Poda 3: Validação de Pontuação Semântica da Estratégia ──
            eq_score = client.policy_engine.strategy.evaluate_equipment_ability(state, eq)
            if eq_score <= 0.0 and not (is_prevention_eq and (opp_power > 0 or arcane_dmg > 0)):
                continue

            eq_cost = client.policy_engine.get_weapon_cost(eq_name, eq, state)
            floating_res, total_res = client.policy_engine.calculate_available_resources(state)
            if total_res >= eq_cost:
                eq_id = eq.get("actionDataOverride", str(eq_idx))
                reaction_candidates.append({
                    "type": "equipment_ability",
                    "slot_idx": eq_idx,
                    "idx": eq_idx,
                    "name": eq_name,
                    "card_id": str(eq_id),
                    "mode": eq_action,
                    "score": float(eq_score),
                    "_attempts": attempts,
                    "_chat": f"<b>[Turno {turn_num}] ⚡ Reação de Equipamento</b> -> <b>{eq_name}</b> (Modo {eq_action})",
                    "_log": f"[AÇÃO JOGADOR {client.player_id}] Ativou Reação/Instant (Equipamento) -> {eq_name} (ID: {eq_id}, Custo: {eq_cost})",
                })

    if reaction_candidates:
        chosen = reaction_candidates[0]
        engine = getattr(client, "policy_engine", None)
        if (
            len(reaction_candidates) > 1
            and engine is not None
            and getattr(engine, "model", None) is not None
            and hasattr(engine.model, "evaluate_decision")
        ):
            try:
                import numpy as np
                from ai.env.decision import build_decision
                dec = build_decision(state, reaction_candidates, phase=turn_phase, player_id=getattr(client, "player_id", 1))
                try:
                    eval_res = engine.model.evaluate_decision(dec, str(getattr(engine, "device", "cpu")))
                except TypeError:
                    eval_res = engine.model.evaluate_decision(dec)
                probs = np.asarray(eval_res[0] if isinstance(eval_res, tuple) else eval_res, dtype=np.float32).reshape(-1)
                if len(probs) >= len(reaction_candidates):
                    chosen = reaction_candidates[int(np.argmax(probs[:len(reaction_candidates)]))]
            except Exception:
                chosen = reaction_candidates[0]
        client.last_attempted_play = chosen["name"]
        client.reaction_attempts[chosen["name"]] = chosen["_attempts"] + 1
        public_cands = [{k: v for k, v in rc.items() if not k.startswith("_")} for rc in reaction_candidates]
        _record_phase_trajectory_step(
            client,
            state,
            phase=turn_phase,
            chosen_name=chosen["name"],
            chosen_mode=chosen["mode"],
            chosen_slot_idx=chosen["slot_idx"],
            candidates=public_cands,
        )
        client.send_chat_log(chosen["_chat"], highlight=True, bg_color="#14532d", text_color="#4ade80")
        client.log(chosen["_log"])
        client.send_action(mode=chosen["mode"], card_id=chosen["card_id"], button_input=chosen["name"])
        time.sleep(0.002)
        return True

    pass_btn = None
    for b in (prompt_buttons or []):
        cap = str(b.get("caption", "")).lower()
        if "pass" in cap or "ok" in cap or "done" in cap or b.get("mode") in (99, 100, 101):
            pass_btn = b
            break

    if pass_btn:
        client.log(f"[AÇÃO JOGADOR {client.player_id}] Passou Reação ({pass_btn.get('caption', 'Pass')})")
        client.send_action(mode=pass_btn.get("mode", 99), button_input=str(pass_btn.get("buttonInput", "")))
    else:
        client.send_action(mode=99, button_input="")
    time.sleep(0.002)
    return True

def handle_arsenal_phase(client, state: dict, turn_num: int) -> bool:
    """Gerencia a fase de colocação estratégica no Arsenal (ARS)."""
    tp_raw = state.get("turnPhase", "M")
    turn_phase = str(tp_raw.get("turnPhase", "M")) if isinstance(tp_raw, dict) else str(tp_raw or "M")
    if turn_phase != "ARS":
        return False

    ars_choice = client.policy_engine.select_arsenal_card(state)
    if ars_choice:
        c_name, c_id = ars_choice
        _record_phase_trajectory_step(
            client,
            state,
            phase="ARS",
            chosen_name=c_name,
            chosen_mode=4,
            chosen_slot_idx=int(getattr(client.policy_engine, "last_arsenal_chosen_slot_idx", 0) or 0),
            candidates=getattr(client.policy_engine, "last_arsenal_candidates", None),
            policy_dist=getattr(client.policy_engine, "last_arsenal_policy_dist", None),
            policy_k=getattr(client.policy_engine, "last_arsenal_policy_k", None),
        )
        chat_msg = f"<b>[Turno {turn_num}] 📥 Arsenal Estratégico</b> -> <b>{c_name}</b>"
        client.send_chat_log(chat_msg, highlight=True, bg_color="#312e81", text_color="#818cf8")
        client.log(f"[AÇÃO JOGADOR {client.player_id}] Colocou no Arsenal -> {c_name}")
        client.send_action(mode=4, card_id=str(c_id), button_input=str(c_id))
        time.sleep(0.002)
        return True
    client.send_action(mode=99, button_input="")
    time.sleep(0.002)
    return True

def handle_main_action_phase(client, state: dict, turn_num: int, turn_phase: str, prompt_buttons: list, unpayable_set: set) -> bool:
    """Gerencia a fase principal de ação/ataque (M, STARTTURN, RESOLUTIONSTEP), AP, Teklovossen e seleção de ataque."""
    is_my_turn = bool(state.get("amIActivePlayer", False)) or (str(state.get("turnPlayer", "")) == str(client.player_id)) or (str(state.get("playerID", "")) == str(state.get("turnPlayer", "")))
    try:
        player_ap = int(state.get("playerAP", state.get("actionPoints", state.get("resources", {}).get("actionPoints", 1))))
    except Exception:
        player_ap = 1

    has_active_teklo = (getattr(client, "teklo_ability_active_turn", -1) == turn_num)
    if has_active_teklo:
        state["teklo_ability_active"] = True

    if is_my_turn and turn_phase in ("M", "STARTTURN", "RESOLUTIONSTEP"):
        if player_ap > 0 or has_active_teklo:
            # ── Telemetria de Plano de Turno e Ataque ──────────────
            current_plan = client.policy_engine.strategy.analyze_turn_plan(state)
            if getattr(client, "last_logged_atk_plan", None) != (turn_num, current_plan.plan_type):
                client.last_logged_atk_plan = (turn_num, current_plan.plan_type)
                plan_badge = f"<b>[Turno {turn_num}] 🎯 Plano de Ataque</b> -> <b>{current_plan.plan_type}</b> ({current_plan.reason})"
                client.send_chat_log(plan_badge, highlight=True, bg_color="#0f172a", text_color="#38bdf8")
                client.log(f"[PLANO DE ATAQUE] 🎯 Estratégia: {current_plan.plan_type} - {current_plan.reason}")

            best_attack = client.policy_engine.select_best_attack(state, unpayable_set)
            if best_attack:
                client.last_attempted_play = best_attack["name"]
                score_val = best_attack.get("score", 0.0)
                board_eval = client.evaluate_board_state(state)

                if best_attack.get("type") == "equipment_ability" and hasattr(client, "equipment_tracker"):
                    client.equipment_tracker.track_activation(
                        hero=client.hero_name,
                        eq_name=best_attack["name"],
                        turn=turn_num,
                        pre_eval=board_eval,
                    )

                # ── Capturar e registrar log ISMCTS (se presente) ────────
                ismcts_log = best_attack.pop("_ismcts_log", None)
                if ismcts_log:
                    try:
                        client.policy_engine.ismcts_logger.log(
                            ismcts_log=ismcts_log,
                            turn=turn_num,
                            phase=turn_phase,
                        )
                    except Exception:
                        pass

                # ── Classificação de Lance no Padrão de Xadrez ──────────
                chat_msg, badge_color = format_attack_chat_message(
                    turn_num=turn_num,
                    card_name=best_attack["name"],
                    score_val=score_val,
                    board_eval=board_eval,
                    mcts_sims=client.policy_engine.num_mcts_sims,
                    has_go_again=bool(best_attack.get("has_go_again")),
                    is_ismcts=bool(ismcts_log)
                )
                client.send_chat_log(chat_msg, highlight=True, bg_color="#0f172a", text_color=badge_color)

                # ── Gravação de Trajetória para Treinamento (Distilação MCTS / Teacher) ──
                _record_phase_trajectory_step(
                    client,
                    state,
                    phase=turn_phase,
                    chosen_name=best_attack["name"],
                    chosen_mode=int(best_attack.get("mode", 27)),
                    chosen_slot_idx=int(best_attack.get("slot_idx", best_attack.get("idx", 0)) or 0),
                    candidates=getattr(client.policy_engine, "last_attack_candidates", None) or [best_attack],
                    policy_dist=best_attack.get("_policy_dist", None),
                    ismcts_log=ismcts_log,
                    policy_k=best_attack.get("_policy_k"),
                )

                raw_type = str(best_attack.get("type", "ação")).lower()
                atk_type = raw_type.replace("_", " ").title()
                atk_name = best_attack["name"]
                atk_power = best_attack.get("power", 0)
                atk_cost = best_attack.get("cost", 0)
                if raw_type in ("hero_ability", "weapon_buff", "equipment_ability") and atk_power <= 0:
                    if raw_type == "hero_ability" and "teklo" in str(client.hero_name).lower():
                        client.teklo_ability_active_turn = turn_num
                    client.log(f"[AÇÃO JOGADOR {client.player_id}] Ativou -> {atk_name} (Tipo: {atk_type}, Custo: {atk_cost})")
                elif atk_power <= 0 and raw_type not in ("weapon", "attack action", "aa"):
                    client.log(f"[AÇÃO JOGADOR {client.player_id}] Jogou Ação/Aura -> {atk_name} (Tipo: {atk_type}, Custo: {atk_cost})")
                else:
                    client.attacks_made += 1
                    client.log(f"[AÇÃO JOGADOR {client.player_id}] Atacou com -> {atk_name} (Tipo: {atk_type}, Poder: {atk_power}, Custo: {atk_cost})")

                client.send_action(mode=best_attack["mode"], card_id=best_attack["card_id"], button_input=best_attack["name"])
                time.sleep(0.002)
                return True

    return False

def handle_pass_buttons(client, prompt_buttons: list, turn_phase: str) -> bool:
    """Passa prioridade acionando botões de prompt disponíveis ou enviando o modo padrão 99."""
    if prompt_buttons:
        for btn in prompt_buttons:
            cap = str(btn.get("caption", "")).lower()
            cap_words = set(cap.split())
            if "pass" in cap or cap_words & {"done", "ok", "end"} or cap in ("end turn", "pass priority", "end phase"):
                client.log(f"[AÇÃO JOGADOR {client.player_id}] Clicou '{btn.get('caption')}'")
                client.send_action(mode=btn.get("mode", 99), button_input=btn.get("buttonInput", ""))
                time.sleep(0.002)
                return True

    client.log(f"[AÇÃO JOGADOR {client.player_id}] Passou prioridade / Fim de Ações (Fase: {turn_phase})")
    client.send_action(mode=99, button_input="")
    time.sleep(0.01)
    return True
