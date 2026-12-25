import time
import random

def extract_popup_cards(popup: dict = None, state: dict = None) -> list:
    """Extrai com segurança a lista de cartas selecionáveis do popup/estado em qualquer formato."""
    if not isinstance(popup, dict):
        popup = {}
    p_data = popup.get("data", popup) if isinstance(popup.get("data"), dict) else popup
    p_inner = popup.get("popup", {}) if isinstance(popup.get("popup"), dict) else {}
    pip = {}
    if isinstance(state, dict):
        pip = state.get("playerInputPopUp") or state.get("playerInputPopup") or {}
        if not isinstance(pip, dict):
            pip = {}

    candidates = [
        p_data.get("cards"),
        p_data.get("cardsArray"),
        p_data.get("cardsMultiZone"),
        popup.get("cards"),
        popup.get("cardsArray"),
        popup.get("cardsMultiZone"),
        p_inner.get("cards"),
        p_inner.get("cardsArray"),
        p_inner.get("cardsMultiZone"),
        pip.get("cards"),
        pip.get("cardsMultiZone"),
        pip.get("cardsArray"),
    ]
    for c in candidates:
        if isinstance(c, list) and c:
            return c
    return []

def score_choice_candidate(client, candidate, turn_phase: str = "", state: dict = None, popup: dict = None) -> float:
    """Pontua um candidato para escolha múltipla ou alvo de primeira tentativa."""
    c_name = ""
    c_mode = 0
    c_override = ""
    c_label = ""
    if isinstance(candidate, dict):
        c_name = str(
            candidate.get("cardNumber")
            or candidate.get("name")
            or candidate.get("caption")
            or candidate.get("buttonInput")
            or ""
        ).lower()
        c_mode = int(candidate.get("mode", 0) or 0)
        c_override = str(candidate.get("actionDataOverride", "")).lower()
        c_label = str(candidate.get("label", "")).lower()
    else:
        c_name = str(candidate).lower()

    # Candidatos desabilitados/arremessados/quebrados em popups recebem penalidade máxima
    if isinstance(candidate, dict):
        is_unavailable = bool(
            candidate.get("overlay") == 1
            or candidate.get("isBroken") is True
            or candidate.get("status") in ("broken", "destroyed", "unavailable")
            or (candidate.get("status") == 0 and candidate.get("action") == 16)
        )
        if is_unavailable:
            return -500.0

    # Pass tem prioridade mínima a menos que seja forçado
    if c_name in ("pass", "pass priority", "cancel") or c_mode == 10000:
        return -100.0

    state = state or {}
    popup_obj = popup if isinstance(popup, dict) else {}
    p_title = str(popup_obj.get("title") or popup_obj.get("caption") or popup_obj.get("text") or "").lower()
    p_prompt = str(state.get("promptText") or "").lower()

    # Contexto de Sinking / Bottom / Discard / Banish de Cemitério
    is_sink = any(k in p_title or k in p_prompt for k in ["sink", "bottom", "providence"])
    is_banish_prompt = "banish" in p_title or "banish" in p_prompt
    is_gy_choice = turn_phase in ("CHOOSEDISCARD", "MAYCHOOSEDISCARD", "MULTICHOOSEDISCARD")
    is_self_discard = (
        not is_banish_prompt
        and (
            ("DISCARD" in turn_phase and turn_phase not in ("CHOOSEDISCARD", "MAYCHOOSEDISCARD"))
            or "discard" in p_title
            or "discard" in p_prompt
        )
    )

    # Identificar se o candidato é do Arsenal
    arsenal = state.get("playerArsenal") or state.get("playerArse") or []
    arsenal_names = [str(a.get("cardNumber", a.get("name", "")) if isinstance(a, dict) else a).lower() for a in arsenal]
    is_from_arsenal = (
        "ars" in c_override
        or "arsenal" in c_label
        or (c_name in arsenal_names and len(arsenal_names) > 0)
    )

    # Checagem de ameaça ao Arsenal (ex: Command and Conquer, Leave No Witnesses)
    active_chain = state.get("activeChainLink") or {}
    incoming_name = str(active_chain.get("cardNumber", "")).lower()
    is_arsenal_threat = len(arsenal) > 0 and any(k in incoming_name for k in [
        "command_and_conquer", "leave_no_witnesses", "wreck_havoc", "eradicate", "humble", "righteous_cleansing"
    ])

    # Se for escolha de afundar (Crown of Providence / Sink Below) e o Arsenal está em perigo iminente:
    # A carta do Arsenal DEVE ser afundada imediatamente para salvá-la e comprar uma nova carta!
    if is_sink and is_arsenal_threat:
        if is_from_arsenal:
            return 150.0  # Protege o Arsenal salvando a carta no deck e comprando 1 nova
        else:
            return -50.0  # Não afunda da mão se precisa salvar o Arsenal

    score = 0.0
    c_info = client.policy_engine.extract_card_info({"cardNumber": c_name}) if hasattr(client, "policy_engine") else {}
    score += float(c_info.get("power", 0))

    # Prioridades específicas por sinergia e valor
    if any(k in c_name for k in ["leave_no_witnesses", "codex_of_frailty", "pulsewave", "conqueror_of_the_high_seas"]):
        score += 25.0
    elif any(k in c_name for k in ["arrow", "harpoon", "bolt", "trophy"]):
        score += 20.0
    elif any(k in c_name for k in ["boom_grenade", "convection_amplifier", "penetration_script", "foundry_heart"]):
        score += 18.0
    elif any(k in c_name for k in ["riggermortis", "sawbones", "zenith_blade", "edict_of_steel", "sink_below"]):
        score += 15.0
    elif c_info.get("pitch") == 1:
        score += 6.0
    elif c_info.get("has_go_again"):
        score += 5.0

    # Prioridade para Adagas em modais de seleção (ex: Flick Knives / Pain in the Backside)
    if "dagger" in c_name or "kunai" in c_name or "spider's_bite" in c_name or "kodachi" in c_name or "scalpel" in c_name or "huntsman" in c_name or "orbitoclast" in c_name:
        score += 22.0

    # ── Alvo de Ataque: Se o modal for escolha de alvo (CHOOSETARGET, CHOOSECARD, etc.)
    # e houver opção de atacar/destruir um Aliado inimigo (ex: Riggermortis, Sawbones, Anka),
    # priorizar eliminar o aliado com alto poder para cessar o dano recorrente!
    if "TARGET" in turn_phase or "CHOOSE" in turn_phase:
        if any(a_name in c_name for a_name in ["riggermortis", "sawbones"]):
            score += 30.0  # Alvo de altíssima prioridade (poder 6 recorrente)
        elif any(a_name in c_name for a_name in ["anka", "chum", "scooba"]):
            score += 20.0  # Aliado intermediário


    # Levia / Shadow Brute: ao banir cartas do cemitério, priorizar fortemente cartas de poder 6+
    # para ativar a habilidade da Levia e desligar Blood Debt na End Phase (CR 8.5.8).
    if is_banish_prompt or is_gy_choice:
        hero_low = str(state.get("playerHero") or state.get("hero") or getattr(client, "hero_name", "")).lower()
        if "levia" in hero_low:
            c_power = int(c_info.get("power", 0))
            c_text = str(c_info.get("text", "")).lower()
            c_kws = str(c_info.get("keywords", "")).lower()
            has_bd = "blood debt" in c_text or "blood debt" in c_kws
            if c_power >= 6:
                return 60.0 + float(c_power) - (5.0 if has_bd else 0.0)
            return -15.0 if has_bd else float(c_power)

    # Se for para descartar ou afundar (e não era para salvar o Arsenal):
    # Inverte o score para descartar/afundar a PIOR carta (ciclando e preservando peças nobres)
    if is_self_discard or is_sink:
        # Nunca afundar o Arsenal se ele não estava sob ameaça
        if is_from_arsenal and is_sink:
            return -200.0
        return -score

    return score

def rank_choice_candidates(client, candidates: list, turn_phase: str = "", state: dict = None, popup: dict = None) -> list:
    """Ordena uma lista de candidatos do mais recomendado ao menos recomendado."""
    return sorted(candidates, key=lambda c: score_choice_candidate(client, c, turn_phase=turn_phase, state=state, popup=popup), reverse=True)

def check_and_handle_anti_loop(client, state: dict, turn_num: int, turn_phase: str, prompt_buttons: list, unpayable_set: set) -> bool:
    """Rastreia histórico de fases e estados repetidos, aplicando ações forçadas de escape de loop."""
    if not hasattr(client, "recent_phases"):
        client.recent_phases = []
        
    phase_sig = f"{turn_phase}_{getattr(client, 'last_attempted_play', '')}"
    client.recent_phases.append(phase_sig)
    if len(client.recent_phases) > 20:
        client.recent_phases.pop(0)

    # Guarda Anti-Loop: Evita ficar preso no mesmo estado
    state_sig = (turn_num, turn_phase, len(state.get("playerHand", [])), state.get("playerHealth"), state.get("opponentHealth"))
    if not hasattr(client, "last_state_sig"):
        client.last_state_sig = None
        client.consecutive_same_state = 0
        
    if client.last_state_sig == state_sig:
        client.consecutive_same_state += 1
    else:
        client.last_state_sig = state_sig
        client.consecutive_same_state = 0

    is_cyclic_loop = client.recent_phases.count(phase_sig) >= 3
    is_stuck_state = client.consecutive_same_state > 4

    if is_stuck_state or is_cyclic_loop:
        if hasattr(client, "last_attempted_play") and client.last_attempted_play:
            unpayable_set.add(client.last_attempted_play)

        # Acumula contador para evitar loop eterno de anti-loop
        client._anti_loop_streak = getattr(client, "_anti_loop_streak", 0) + 1

        if turn_phase in ("DOCRANK", "YESNO"):
            client.log(f"[AÇÃO JOGADOR {client.player_id}] Anti-Loop ({turn_phase}) -> Forçando NO (Mode 20)")
            client.send_action(mode=20, button_input="NO")
            client.recent_phases.clear()
            client.consecutive_same_state = 0
            time.sleep(0.15)
            return True

        if turn_phase in ("MAYCHOOSEMULTIZONE", "MAYMULTICHOOSETEXT", "CHOOSEHANDCANCEL"):
            client.log(f"[AÇÃO JOGADOR {client.player_id}] Anti-Loop ({turn_phase}) -> Pass (Mode 99)")
            client.send_action(mode=99, button_input="PASS")
            client.recent_phases.clear()
            client.consecutive_same_state = 0
            time.sleep(0.15)
            return True

        if turn_phase == "CHOOSEMULTIZONE":
            popup = state.get("popup") or state.get("playerInputPopUp") or state.get("playerInputPopup") or {}
            form_opts = popup.get("formOptions", {}) if isinstance(popup, dict) else {}
            is_multi_form = (
                form_opts.get("mode") == 19
                or form_opts.get("maxCount", 0) >= 2
                or form_opts.get("maxNo", 0) >= 2
                or "MULTICHOOSEDISCARD" in turn_phase
                or turn_phase in ("MULTICHOOSE", "MULTICHOOSEHAND")
            )
            if is_multi_form:
                client.log(f"[AÇÃO JOGADOR {client.player_id}] Anti-Loop ({turn_phase}) Multi-Form -> Forçando índice 0 (Mode 19)")
                client.send_action(mode=19, chk_count=1, chk_input=["0"])
            else:
                cards_arr = extract_popup_cards(popup, state)

                c0 = cards_arr[0] if cards_arr else {}
                target_id = str(c0.get("actionDataOverride") or "0") if isinstance(c0, dict) else "0"
                client.log(f"[AÇÃO JOGADOR {client.player_id}] Anti-Loop ({turn_phase}) Seleção Única -> Mode 16, Target {target_id}")
                client.send_action(mode=16, card_id=target_id, button_input=target_id)
            client.recent_phases.clear()
            client.consecutive_same_state = 0
            time.sleep(0.15)
            return True

        if any(k in turn_phase for k in ("MULTICHOOSE", "CHOOSEMULTI")) and turn_phase not in ("MULTICHOOSETEXT", "MAYMULTICHOOSETEXT"):
            if "MAY" in turn_phase:
                client.log(f"[AÇÃO JOGADOR {client.player_id}] Anti-Loop ({turn_phase}) -> Pass (Mode 99)")
                client.send_action(mode=99, button_input="PASS")
            else:
                client.log(f"[AÇÃO JOGADOR {client.player_id}] Anti-Loop ({turn_phase}) -> Forçando índice 0 (Mode 19)")
                client.send_action(mode=19, chk_count=1, chk_input=["0"])
            client.recent_phases.clear()
            client.consecutive_same_state = 0
            time.sleep(0.15)
            return True

        # MULTICHOOSETEXT: fase de seleção de texto obrigatória (ex: Fabricate do Teklovossen).
        # O servidor NÃO aceita PASS (mode=99); deve-se enviar mode=19 selecionando pelo menos 1 item.
        if turn_phase == "MULTICHOOSETEXT":
            client.log(f"[AÇÃO JOGADOR {client.player_id}] Anti-Loop (MULTICHOOSETEXT) -> Selecionando índice 0 (Mode 19)")
            client.send_action(mode=19, chk_count=1, chk_input=["0"])
            client.recent_phases.clear()
            client.consecutive_same_state = 0
            time.sleep(0.15)
            return True

        # BUTTONINPUT / BUTTONINPUTNOPASS: O servidor NÃO aceita PASS (mode=99); deve-se escolher um botão válido.
        if turn_phase in ("BUTTONINPUT", "BUTTONINPUTNOPASS"):
            avail_buttons = prompt_buttons or []
            if not avail_buttons and isinstance(state.get("playerInputPopUp"), dict):
                avail_buttons = state["playerInputPopUp"].get("buttons") or []
            elif not avail_buttons and isinstance(state.get("playerInputPopup"), dict):
                avail_buttons = state["playerInputPopup"].get("buttons") or []

            chosen_val = "1"
            chosen_mode = 17
            if avail_buttons:
                idx = min(client.consecutive_same_state - 2, len(avail_buttons) - 1) if client.consecutive_same_state > 2 else 0
                chosen_btn = avail_buttons[max(0, idx)]
                chosen_val = str(chosen_btn.get("buttonInput", "1"))
                chosen_mode = chosen_btn.get("mode", 17)

            client.log(f"[AÇÃO JOGADOR {client.player_id}] Anti-Loop ({turn_phase}) -> Forçando Botão ({chosen_val}, Mode {chosen_mode})")
            client.send_action(mode=chosen_mode, button_input=chosen_val)
            client.recent_phases.clear()
            client.consecutive_same_state = 0
            time.sleep(0.15)
            return True

        fallback_mode = 10000 if turn_phase in ("P", "PAYGOLDORPITCH") else 99
        chosen_btn = None
        if prompt_buttons:
            if turn_phase in ("P", "PAYGOLDORPITCH"):
                for b in prompt_buttons:
                    if "cancel" in str(b.get("caption", "")).lower() or b.get("mode") == 10000:
                        chosen_btn = b
                        break
            else:
                for b in prompt_buttons:
                    cap = str(b.get("caption", "")).lower()
                    if ("pass" in cap or "done" in cap or "ok" in cap or b.get("mode") in (99, 101)) and "undo" not in cap:
                        chosen_btn = b
                        break

        if chosen_btn:
            client.log(f"[AÇÃO JOGADOR {client.player_id}] Anti-Loop ({turn_phase}) -> {chosen_btn.get('caption', 'Pass')}")
            client.send_action(mode=chosen_btn.get("mode", fallback_mode), button_input=str(chosen_btn.get("buttonInput", "")))
        else:
            client.log(f"[AÇÃO JOGADOR {client.player_id}] Anti-Loop ({turn_phase}) -> Passando/Cancelando (Mode {fallback_mode})")
            client.send_action(mode=fallback_mode, button_input="")
        client.recent_phases.clear()
        client.consecutive_same_state = 0
        time.sleep(0.15)
        return True

    return False

def handle_popup_and_choices(client, state: dict, turn_phase: str, popup: dict, prompt_buttons: list, unpayable_set: set) -> bool:
    """Trata modais, popups, inputs de nome, multichoose e escolhas de zona/texto."""
    # 0. Tratar INPUTCARDNAME
    if turn_phase == "INPUTCARDNAME":
        from ai.bot_runtime.card_name_oracle import get_learned_card_name_target
        chosen_card_name = get_learned_card_name_target(client, state)
        client.log(f"[AÇÃO JOGADOR {client.player_id}] Nomeou carta (INPUTCARDNAME) -> '{chosen_card_name}'")
        client.send_action(mode=30, input_text=chosen_card_name)
        time.sleep(0.002)
        return True

    # 1. Tratar Decisões de Crank e YESNO / Modal Triggers
    if turn_phase in ("DOCRANK", "YESNO"):
        if turn_phase == "DOCRANK":
            is_my_turn = state.get("amIActivePlayer", False) or (str(state.get("turnPlayer", "")) == str(client.player_id))
            ap = int(state.get("playerAP", state.get("actionPoints", 0)) or 0)
            hand = state.get("playerHand") or []
            needs_ap = ap < 1 or any(
                isinstance(c, dict) and str(c.get("type", "")).upper() not in ("I", "DR", "AR", "INSTANT")
                for c in hand
            )
            if is_my_turn and needs_ap:
                choice = "YES"
                reason = "Necessita +1 AP (Tempo/Cartas na Mão)"
            elif is_my_turn:
                choice = "NO"
                reason = "AP Suficiente (Preservar Item)"
            else:
                choice = "NO"
                reason = "Turno Oponente (Preservar Item)"
                
            client.log(f"[AÇÃO JOGADOR {client.player_id}] Decisão Crank ({reason}) -> {choice}")
            client.send_action(mode=20, button_input=choice)
            time.sleep(0.002)
            return True
        else:
            floating_res, total_res = client.policy_engine.calculate_available_resources(state)
            hand = state.get("playerHand", [])
            
            # Se não temos recursos ou cartas de pitch suficientes para custos adicionais, responder NO
            if total_res < 2 and len(hand) <= 1:
                choice = "NO"
                reason = "Recursos Insuficientes"
            elif hasattr(client, "last_attempted_play") and client.last_attempted_play in unpayable_set:
                choice = "NO"
                reason = "Carta Bloqueada Anti-Loop"
            else:
                choice = "YES"
                reason = "Aceito"
                
            client.log(f"[AÇÃO JOGADOR {client.player_id}] Decisão YESNO ({reason}) -> {choice}")
            client.send_action(mode=20, button_input=choice)
            time.sleep(0.002)
            return True

    # 2. Tratar Popups Modais e Buscas no Deck / Zonas
    if isinstance(popup, dict) and popup.get("active"):
        p_data = popup.get("popup", {})
        p_type = p_data.get("type", "")
        
        if p_type in ("YESNO", "DOCRANK"):
            is_my_turn = state.get("amIActivePlayer", False) or (str(state.get("turnPlayer", "")) == str(client.player_id))
            if p_type == "DOCRANK":
                ap = int(state.get("playerAP", state.get("actionPoints", 0)) or 0)
                hand = state.get("playerHand") or []
                needs_ap = ap < 1 or any(
                    isinstance(c, dict) and str(c.get("type", "")).upper() not in ("I", "DR", "AR", "INSTANT")
                    for c in hand
                )
                choice = "YES" if (is_my_turn and needs_ap) else "NO"
            else:
                choice = "YES" if is_my_turn else "NO"
            client.log(f"[AÇÃO JOGADOR {client.player_id}] Popup {p_type} -> Respondeu {choice}")
            client.send_action(mode=20, button_input=choice)
            time.sleep(0.002)
            return True
            
        p_buttons = p_data.get("buttons", []) or popup.get("buttons", [])
        valid_p_buttons = [b for b in p_buttons if isinstance(b, dict) and b.get("mode") not in (99, 100)]
        if valid_p_buttons:
            btn = valid_p_buttons[0]
            client.log(f"[AÇÃO JOGADOR {client.player_id}] Popup Botão -> {btn.get('caption', 'OK')} (Mode {btn.get('mode', 17)})")
            client.send_action(mode=btn.get("mode", 17), button_input=btn.get("buttonInput", ""))
            time.sleep(0.002)
            return True
            
        cards_arr = extract_popup_cards(popup, state)
        if cards_arr:
            best_card = cards_arr[0]
            best_idx = 0
            for idx, c in enumerate(cards_arr):
                cid = str(c.get("cardNumber", "")).lower()
                if any(w in cid for w in ["pounder", "core", "amplifier", "grenade", "processor", "mainline", "item"]):
                    best_card = c
                    best_idx = idx
                    break
                    
            c_action = best_card.get("action", 16)
            c_id = best_card.get("actionDataOverride", best_card.get("cardNumber", str(best_idx)))
            
            form_opts = popup.get("formOptions", {}) if isinstance(popup, dict) else {}
            is_multi_form = (
                form_opts.get("mode") == 19
                or form_opts.get("maxCount", 0) >= 2
                or form_opts.get("maxNo", 0) >= 2
                or "MULTICHOOSEDISCARD" in turn_phase
                or turn_phase in ("MULTICHOOSE", "MULTICHOOSEHAND")
            )
            if is_multi_form:
                client.log(f"[AÇÃO JOGADOR {client.player_id}] Escolheu {best_card.get('cardNumber')} no Deck (Mode 19 / Index {best_idx})")
                client.send_action(mode=19, chk_count=1, chk_input=[str(best_idx)])
            else:
                client.log(f"[AÇÃO JOGADOR {client.player_id}] Escolheu {best_card.get('cardNumber')} no Deck (Mode {c_action} / ID {c_id})")
                client.send_action(mode=c_action, card_id=c_id, button_input=str(c_id))
                
            time.sleep(0.002)
            return True

    # 3. Tratar Escolhas de Zonas / Gatilhos (CHOOSECARD, CHOOSETRIGGERS, BUTTONINPUT, etc.)
    if turn_phase in ("BUTTONINPUT", "BUTTONINPUTNOPASS", "CHOOSEARCANE", "CHOOSEFIRSTPLAYER", "CHOOSETRIGGERS"):
        avail_buttons = prompt_buttons or []
        if not avail_buttons and isinstance(popup, dict):
            avail_buttons = popup.get("buttons") or popup.get("promptButtons") or (popup.get("popup", {}) or {}).get("buttons") or []
        if not avail_buttons and isinstance(state.get("playerInputPopUp"), dict):
            avail_buttons = state["playerInputPopUp"].get("buttons") or []

        btn_obj = avail_buttons[0] if avail_buttons else {}
        default_val = "1" if turn_phase in ("BUTTONINPUT", "BUTTONINPUTNOPASS") else "0"
        btn_input = btn_obj.get("buttonInput", default_val)
        btn_mode = btn_obj.get("mode", 17)
        client.log(f"[AÇÃO JOGADOR {client.player_id}] Gatilho/Escolha -> {turn_phase} (Valor: {btn_input}, Modo: {btn_mode})")
        client.send_action(mode=btn_mode, button_input=str(btn_input))
        time.sleep(0.002)
        return True

    if turn_phase in ("CHOOSECARD", "CHOOSECARDID", "MAYCHOOSECARD", "CHOOSEZONE", "CHOOSEDECK", "MAYCHOOSEDECK", "CHOOSEHAND", "MAYCHOOSEHAND", "CHOOSEDISCARD", "MAYCHOOSEDISCARD", "CHOOSEPERMANENT", "MAYCHOOSEPERMANENT", "CHOOSEMYSOUL", "MAYCHOOSEMYSOUL", "CHOOSETARGET"):
        cards_arr = extract_popup_cards(popup, state)
        if not cards_arr and "DISCARD" in turn_phase:
            cards_arr = state.get("playerDiscard", [])
        elif not cards_arr and "HAND" in turn_phase:
            cards_arr = state.get("playerHand", [])

        # Poda Sim2Real: Tratar modais com botões de opção direta (ex.: Transformação do Marionette modo 23)
        pip = state.get("playerInputPopUp") or state.get("playerInputPopup") or {}
        pip_btns = (
            (pip.get("buttons") if isinstance(pip, dict) else None)
            or (popup.get("buttons") if isinstance(popup, dict) else None)
            or (popup.get("popup", {}).get("buttons") if isinstance(popup, dict) and isinstance(popup.get("popup"), dict) else None)
            or []
        )
        valid_btns = [b for b in pip_btns if isinstance(b, dict) and b.get("mode") not in (99, 100)]
        has_interactive_cards = any(
            isinstance(c, dict) and (c.get("action", 0) != 0 or c.get("actionDataOverride"))
            for c in cards_arr
        )

        if valid_btns and not has_interactive_cards:
            chosen_btn = valid_btns[0]
            action_mode = int(chosen_btn.get("mode", 23))
            btn_input = str(chosen_btn.get("buttonInput", ""))
            cid = str(chosen_btn.get("cardID", btn_input))
            client.log(f"[AÇÃO JOGADOR {client.player_id}] Seleção em Modal/Botão -> {turn_phase} (Modo: {action_mode}, Input: {btn_input})")
            client.send_action(mode=action_mode, button_input=btn_input, card_id=cid)
            time.sleep(0.002)
            return True

        best_card_id = "0"
        best_btn_inp = "0"
        if cards_arr:
            best_score = -9999.0
            for idx, c_item in enumerate(cards_arr):
                score = score_choice_candidate(client, c_item, turn_phase=turn_phase, state=state, popup=popup)
                if score > best_score:
                    best_score = score
                    best_card_id = str(c_item.get("actionDataOverride", c_item.get("cardNumber", str(idx)))) if isinstance(c_item, dict) else str(idx)
                    best_btn_inp = best_card_id
        elif valid_btns:
            chosen_btn = valid_btns[0]
            action_mode = int(chosen_btn.get("mode", 23))
            btn_input = str(chosen_btn.get("buttonInput", ""))
            cid = str(chosen_btn.get("cardID", btn_input))
            client.log(f"[AÇÃO JOGADOR {client.player_id}] Seleção em Modal/Botão -> {turn_phase} (Modo: {action_mode}, Input: {btn_input})")
            client.send_action(mode=action_mode, button_input=btn_input, card_id=cid)
            time.sleep(0.002)
            return True

        client.log(f"[AÇÃO JOGADOR {client.player_id}] Seleção Inteligente de Alvo/Zona -> {turn_phase} (CardID: {best_card_id})")
        client.send_action(mode=16, card_id=best_card_id, button_input=best_btn_inp)
        time.sleep(0.002)
        return True

    if any(k in turn_phase for k in ("MULTICHOOSE", "CHOOSEMULTI")) and turn_phase not in ("MULTICHOOSETEXT", "MAYMULTICHOOSETEXT"):
        form_opts = popup.get("formOptions", {}) if isinstance(popup, dict) else {}
        is_multi_form = (
            form_opts.get("mode") == 19
            or form_opts.get("maxCount", 0) >= 2
            or form_opts.get("maxNo", 0) >= 2
            or "MULTICHOOSEDISCARD" in turn_phase
            or turn_phase in ("MULTICHOOSE", "MULTICHOOSEHAND")
        )

        cards_arr = extract_popup_cards(popup, state)

        if turn_phase in ("CHOOSEMULTIZONE", "MAYCHOOSEMULTIZONE") and not is_multi_form:
            if turn_phase == "MAYCHOOSEMULTIZONE" and not cards_arr:
                client.log(f"[AÇÃO JOGADOR {client.player_id}] Escolha Opcional ({turn_phase}) Sem opções -> Pass (Mode 99)")
                client.send_action(mode=99, button_input="PASS")
                time.sleep(0.002)
                return True

            if not cards_arr:
                if form_opts.get("minCount", 0) == 0 or form_opts.get("maxCount", 0) == 0:
                    client.log(f"[AÇÃO JOGADOR {client.player_id}] Multi-Seleção (Sem opções / Max 0) -> Confirmar vazio (Mode 19)")
                    client.send_action(mode=19, chk_count=0, chk_input=[])
                else:
                    client.log(f"[AÇÃO JOGADOR {client.player_id}] {turn_phase} Sem opções -> Pass (Mode 99)")
                    client.send_action(mode=99, button_input="PASS")
                time.sleep(0.002)
                return True

            ranked = rank_choice_candidates(client, cards_arr, turn_phase=turn_phase, state=state, popup=popup)
            best_card = ranked[0]
            best_idx = cards_arr.index(best_card) if best_card in cards_arr else 0
            best_score = score_choice_candidate(client, best_card, turn_phase=turn_phase, state=state, popup=popup)

            # Se todas as opções forem indisponíveis/quebradas (score <= -200) e for escolha opcional, passa (Mode 99)
            if turn_phase == "MAYCHOOSEMULTIZONE" and best_score <= -200.0:
                client.log(f"[AÇÃO JOGADOR {client.player_id}] {turn_phase} Todas as opções indisponíveis/quebradas -> Pass (Mode 99)")
                client.send_action(mode=99, button_input="PASS")
                time.sleep(0.002)
                return True

            best_card_id = str(best_card.get("actionDataOverride") or best_card.get("cardNumber") or best_idx) if isinstance(best_card, dict) else str(best_card)
            action_mode = int(best_card.get("action", 16) or 16) if isinstance(best_card, dict) else 16
            client.log(f"[AÇÃO JOGADOR {client.player_id}] Seleção Única Alvo ({turn_phase}) -> Mode {action_mode}, ID {best_card_id}")
            client.send_action(mode=action_mode, card_id=best_card_id, button_input=best_card_id)
            time.sleep(0.002)
            return True

        hand = state.get("playerHand", [])
        target_list = cards_arr if cards_arr else hand

        max_cnt = form_opts.get("maxCount", len(target_list))
        if not target_list or max_cnt == 0:
            if turn_phase.startswith("MAY") or form_opts.get("minCount", 0) == 0:
                if turn_phase.startswith("MAY"):
                    client.log(f"[AÇÃO JOGADOR {client.player_id}] Escolha Opcional ({turn_phase}) Sem opções -> Pass (Mode 99)")
                    client.send_action(mode=99, button_input="PASS")
                else:
                    client.log(f"[AÇÃO JOGADOR {client.player_id}] Multi-Seleção (Sem opções / Min 0) -> Confirmar vazio (Mode 19)")
                    client.send_action(mode=19, chk_count=0, chk_input=[])
            else:
                client.log(f"[AÇÃO JOGADOR {client.player_id}] Multi-Seleção (Sem opções / Max 0) -> Confirmar vazio (Mode 19)")
                client.send_action(mode=19, chk_count=0, chk_input=[])
            time.sleep(0.002)
            return True

        btn_inp = "0"
        if prompt_buttons:
            for b in prompt_buttons:
                if b.get("mode") == 19 or "submit" in str(b.get("caption", "")).lower() or "ok" in str(b.get("caption", "")).lower():
                    btn_inp = str(b.get("buttonInput", "0"))
                    break

        if "DISCARD" in turn_phase:
            count_to_pick = int(form_opts.get("maxCount", form_opts.get("count", form_opts.get("minCount", 1))))
            if count_to_pick > len(target_list):
                count_to_pick = len(target_list)

            scored_indices = sorted(
                range(len(target_list)),
                key=lambda idx: score_choice_candidate(client, target_list[idx], turn_phase=turn_phase, state=state, popup=popup),
                reverse=True
            )
            chk_inp = [str(idx) for idx in scored_indices[:count_to_pick]]
            client.log(f"[AÇÃO JOGADOR {client.player_id}] Descarte Multi-Seleção -> {turn_phase} (Mode: 19, Count: {len(chk_inp)}, Pick: {chk_inp})")
            client.send_action(mode=19, chk_count=len(chk_inp), chk_input=chk_inp, button_input=btn_inp)
            time.sleep(0.002)
            return True

        # Respeito a minCount / minNo de form_opts (ex: Decompose exige 3 cartas: 2 Earth + 1 Action)
        min_cnt = int(form_opts.get("minNo", form_opts.get("minCount", 1)))
        max_cnt = int(form_opts.get("maxNo", form_opts.get("maxCount", len(target_list))))

        # Tratamento dedicado para mecânica Decompose
        is_decompose = (
            min_cnt == 3
            or "decompose" in str(state.get("promptText", "")).lower()
            or "decompose" in str((popup if isinstance(popup, dict) else {}).get("title", "")).lower()
            or "earth" in str(state.get("promptText", "")).lower() and "action" in str(state.get("promptText", "")).lower()
        )

        if is_decompose:
            from ai.policy.constants import _get_cards_db
            cdb = _get_cards_db()
            earth_indices = []
            action_indices = []

            for idx, c_item in enumerate(target_list):
                c_name = str(c_item.get("cardNumber") if isinstance(c_item, dict) else c_item).lower()
                c_meta = cdb.get(c_name, {})
                c_talents = str(c_meta.get("talents", c_meta.get("talent", ""))).upper()
                c_type = str(c_meta.get("type", "")).upper()

                is_earth = "EARTH" in c_talents or "earth" in c_name or any(k in c_name for k in ["autumn", "rootbound", "boulder", "fruits", "crumble"])
                is_action = c_type in ("A", "AA", "ACTION", "ATTACK ACTION") or not is_earth

                if is_earth:
                    earth_indices.append(idx)
                if is_action:
                    action_indices.append(idx)

            # Para um decompose válido são necessárias 2 cartas de Terra e 1 de Ação
            chosen_decomp = []
            if len(earth_indices) >= 2:
                # Ordena cartas de Terra por menor valor para preservar recursos mais valiosos
                earth_sorted = sorted(earth_indices, key=lambda i: score_choice_candidate(client, target_list[i], turn_phase=turn_phase, state=state, popup=popup))
                chosen_decomp.extend(earth_sorted[:2])

                # Escolhe 1 ação que não esteja entre as duas terras selecionadas
                avail_actions = [i for i in action_indices if i not in chosen_decomp]
                if avail_actions:
                    avail_actions.sort(key=lambda i: score_choice_candidate(client, target_list[i], turn_phase=turn_phase, state=state, popup=popup))
                    chosen_decomp.append(avail_actions[0])

            if len(chosen_decomp) == 3:
                chk_cnt = 3
                chk_inp = [str(i) for i in chosen_decomp]
                client.log(f"[AÇÃO JOGADOR {client.player_id}] Decompose Multi-Seleção -> Mode 19 (Count: 3, Pick: {chk_inp})")
                client.send_action(mode=19, button_input=btn_inp, chk_count=chk_cnt, chk_input=chk_inp)
                time.sleep(0.002)
                return True
            elif turn_phase.startswith("MAY"):
                client.log(f"[AÇÃO JOGADOR {client.player_id}] Decompose Opcional sem 3 cartas válidas -> Pass (Mode 99)")
                client.send_action(mode=99, button_input="PASS")
                time.sleep(0.002)
                return True

        # Heurística Tática Geral para Seleção Múltipla
        scored_indices = sorted(
            range(len(target_list)),
            key=lambda idx: score_choice_candidate(client, target_list[idx], turn_phase=turn_phase, state=state, popup=popup),
            reverse=True
        )

        count_to_pick = max(1, min_cnt)
        if count_to_pick > len(target_list):
            count_to_pick = len(target_list)

        chk_cnt = count_to_pick
        chk_inp = [str(idx) for idx in scored_indices[:count_to_pick]]

        client.log(f"[AÇÃO JOGADOR {client.player_id}] Multi-Seleção -> {turn_phase} (Mode: 19, Count: {chk_cnt}, Pick: {chk_inp})")
        client.send_action(mode=19, button_input=btn_inp, chk_count=chk_cnt, chk_input=chk_inp)
        time.sleep(0.002)
        return True

    # Handler dedicado para MULTICHOOSETEXT / MAYMULTICHOOSETEXT
    # Usado por cartas com efeito de Fabricate (Teklovossen, Dash IO), escolhas de efeitos de texto, etc.
    if turn_phase in ("MULTICHOOSETEXT", "MAYMULTICHOOSETEXT"):
        popup_obj = popup if isinstance(popup, dict) else {}
        form_opts = popup_obj.get("formOptions", {}) if isinstance(popup_obj, dict) else {}
        min_no = int(form_opts.get("minNo", 0))
        max_no = int(form_opts.get("maxNo", form_opts.get("maxCount", 1)))

        multi_text = (
            state.get("multiChooseText")
            or popup_obj.get("multiChooseText")
            or (popup_obj.get("popup", {}) or {}).get("multiChooseText")
            or []
        )

        is_optional = (turn_phase == "MAYMULTICHOOSETEXT") or (min_no == 0)
        if is_optional and not multi_text:
            client.log(f"[AÇÃO JOGADOR {client.player_id}] {turn_phase} Opcional/Sem itens -> Pass (Mode 99)")
            client.send_action(mode=99, button_input="PASS")
            time.sleep(0.002)
            return True

        n_select = max(1, min_no) if not is_optional else min(1, max_no)
        n_available = len(multi_text) if multi_text else max(1, n_select)
        n_select = min(n_select, n_available)

        # Avaliação semântica e inteligente das opções de texto na PRIMEIRA tentativa
        def _score_text_option(opt_obj) -> float:
            raw_text = str(opt_obj.get("text", opt_obj.get("caption", opt_obj.get("label", opt_obj))) if isinstance(opt_obj, dict) else opt_obj).lower()
            s = 0.0
            if any(w in raw_text for w in ["evo", "equipment", "item", "pounder", "crank"]):
                s += 15.0
            if any(w in raw_text for w in ["draw", "action point", "resource", "steam", "counter"]):
                s += 12.0
            if any(w in raw_text for w in ["damage", "attack", "overpower", "dominate", "piercing"]):
                s += 10.0
            if any(w in raw_text for w in ["gold", "silver", "treasure", "token"]):
                s += 8.0
            if any(w in raw_text for w in ["opt", "look", "search"]):
                s += 5.0
            return s

        scored_indices = sorted(range(len(multi_text)), key=lambda i: _score_text_option(multi_text[i]), reverse=True) if multi_text else list(range(n_select))
        chk = [str(i) for i in scored_indices[:n_select]]
        client.log(f"[AÇÃO JOGADOR {client.player_id}] {turn_phase} -> Selecionando opções inteligentes {chk} (Mode 19, minNo={min_no})")
        client.send_action(mode=19, chk_count=n_select, chk_input=chk)
        time.sleep(0.002)
        return True

    if turn_phase in ("CHOOSENUMBER", "DYNPITCH", "NUMBERINPUT"):
        client.log(f"[AÇÃO JOGADOR {client.player_id}] Entrada Numérica (Custo/Valor X) -> {turn_phase}")
        client.send_action(mode=7, button_input="0")
        time.sleep(0.002)
        return True

    if turn_phase in ("CHOOSETOP", "CHOOSEBOTTOM", "HANDTOPBOTTOM"):
        opt_cards = popup.get("cardsArray", popup.get("cards", state.get("deckTop", [])))
        best_score = 0.0
        if opt_cards:
            best_score = -9999.0
            card_sel = ""
            for c in opt_cards:
                sc = score_choice_candidate(client, c, turn_phase=turn_phase, state=state, popup=popup)
                if sc > best_score:
                    best_score = sc
                    card_sel = str(c.get("actionDataOverride", c.get("cardNumber", "")))
        else:
            hand = state.get("playerHand", [])
            card_sel = str(hand[0].get("cardNumber", "")) if hand else ""
        if turn_phase == "CHOOSETOP":
            out_mode = 8
        elif turn_phase == "CHOOSEBOTTOM":
            out_mode = 9
        else:
            out_mode = 12 if (not opt_cards or best_score >= 0) else 13
        client.log(f"[AÇÃO JOGADOR {client.player_id}] Reordenação -> {turn_phase} (Mode {out_mode})")
        client.send_action(mode=out_mode, button_input=card_sel)
        time.sleep(0.002)
        return True

    return False
