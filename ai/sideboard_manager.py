"""
ai/sideboard_manager.py
=======================
Gerenciador de resolução e conformidade de Sideboard para Flesh and Blood.
Trata:
  - Capacidade estrita de 2 mãos para armas e off-hands (CR 2.8.2 e CR 3.0).
  - Resolução de equipamentos e peças Base Evo (Teklovossen).
  - Adaptação tática contra dano arcano (Arcane Barrier / Spellvoid / Quelling) e fadiga.
  - Dimensionamento de baralho mínimo (40 para Blitz, 60 para CC, 65 vs fadiga).
"""

import os
import json
from typing import Dict, Any, List, Tuple, Callable, Optional


def resolve_sideboard(
    deck_url: str,
    deck_format: str,
    opp_hero: str,
    opp_class: str,
    get_card_meta: Callable[[str], dict],
    log_fn: Optional[Callable[[str], None]] = None,
    game_id: str = "",
    player_id: int = 1,
) -> Dict[str, Any]:
    """
    Resolve a configuração ótima e estritamente legal de Herói, Equipamentos,
    Armas e Deck Principal vs Inventário (Sideboard).
    """
    is_cc = deck_format.lower() in ("cc", "compcc", "llcc", "compllcc", "futurecc", "futurell", "gage")
    
    # Detecção dinâmica de traits e dano arcano via classes, talent, keywords e texto da carta de herói
    opp_meta = get_card_meta(opp_hero) if opp_hero else {}
    opp_classes = [str(c).lower() for c in opp_meta.get("classes", [])] + [str(c).lower() for c in opp_meta.get("types", [])]
    opp_class_str = f"{opp_class or ''} {opp_meta.get('class', '')}".upper()
    opp_talent = str(opp_meta.get("talent", "")).upper()
    opp_text = str(opp_meta.get("text", "")).lower()
    opp_keywords = [str(k).lower() for k in opp_meta.get("keywords", [])]

    is_light = "LIGHT" in opp_talent
    is_shadow = "SHADOW" in opp_talent
    is_illusionist = "ILLUSIONIST" in opp_class_str or "illusionist" in opp_classes
    is_arcane_class = (
        "WIZARD" in opp_class_str
        or "RUNEBLADE" in opp_class_str
        or any(ac in opp_classes for ac in ("wizard", "runeblade"))
    )
    is_arcane_meta = "arcane" in opp_text or "runechant" in opp_text or any("arcane" in k or "runechant" in k for k in opp_keywords)
    arcane_heroes = ("kano", "iyslander", "oscilio", "verdance", "blaze", "chane", "viserai", "briar", "vynnset", "florian", "aurora", "emperor")
    is_arcane = is_arcane_class or is_arcane_meta or any(ah in (opp_hero or "").lower() for ah in arcane_heroes)

    # Detecção dinâmica de fadiga baseada no histórico de turnos médios do oponente (SQLite)
    is_fatigue = False
    try:
        from stats.db import get_average_match_length
        avg_turns = get_average_match_length(opp_hero)
        if avg_turns is not None:
            is_fatigue = avg_turns >= 12.0
        else:
            is_fatigue = opp_class in ("guardian", "assassin", "mechanologist")
    except Exception:
        is_fatigue = opp_class in ("guardian", "assassin", "mechanologist")

    min_main = 60 if is_cc else 40
    if is_fatigue and is_cc:
        min_main = 65

    deck_file = deck_url if deck_url.endswith(".json") else f"decks/{deck_url}.json"
    if not os.path.exists(deck_file):
        for p in [f"Talishar/decks/{deck_url}.json", f"Talishar/decks/{deck_url}", "deck.json", "Talishar/deck.json"]:
            if os.path.exists(p):
                deck_file = p
                break

    raw_cards = []
    if os.path.exists(deck_file):
        try:
            with open(deck_file, "r", encoding="utf-8") as f:
                deck_data = json.load(f)
                raw_cards = deck_data.get("cards", [])
        except Exception as e:
            if log_fn:
                log_fn(f"[AVISO] Erro ao ler deck_file {deck_file}: {e}")

    if not raw_cards:
        pdeck_path = f"Talishar/Games/{game_id}/p{player_id}Deck.txt"
        if not os.path.exists(pdeck_path):
            pdeck_path = f"Games/{game_id}/p{player_id}Deck.txt"
        if os.path.exists(pdeck_path):
            try:
                with open(pdeck_path, "r", encoding="utf-8") as f:
                    lines = [l.strip() for l in f if l.strip()]
                if len(lines) >= 2:
                    for cid in lines[0].split() + lines[1].split():
                        raw_cards.append({"identifier": cid, "total": 1})
            except Exception:
                pass

    hero = ""
    head = ""
    chest = ""
    arms = ""
    legs = ""
    quiver = ""
    raw_weapon_candidates = []
    raw_quivers = []
    main_cards = []
    inv = []

    base_head_cands = []
    base_chest_cands = []
    base_arms_cands = []
    base_legs_cands = []

    for c in raw_cards:
        cid = c.get("identifier", "") if isinstance(c, dict) else str(c)
        tot = int(c.get("count", c.get("total", 1))) if isinstance(c, dict) else 1
        if not cid:
            continue
        meta = get_card_meta(cid)
        slot = meta.get("slot", "Deck")
        ctype = str(meta.get("type", ""))
        subtype = str(meta.get("subtype", "")).lower()
        is_demi_hero = slot == "Demi-Hero" or "D" in ctype.split(",") or "demi-hero" in subtype

        if slot == "Hero":
            if not hero:
                hero = cid
        elif is_demi_hero:
            inv.extend([cid] * tot)
        elif slot == "Head":
            base_head_cands.append(cid)
        elif slot == "Chest":
            base_chest_cands.append(cid)
        elif slot == "Arms":
            base_arms_cands.append(cid)
        elif slot == "Legs":
            base_legs_cands.append(cid)
        elif "quiver" in subtype or "quiver" in cid.lower():
            raw_quivers.append(cid)
        elif slot in ("Weapon", "Off-Hand") or meta.get("type") == "W":
            raw_weapon_candidates.append(cid)
        else:
            if "base" in subtype:
                if "head" in subtype:
                    base_head_cands.append(cid)
                elif "chest" in subtype:
                    base_chest_cands.append(cid)
                elif "arms" in subtype:
                    base_arms_cands.append(cid)
                elif "legs" in subtype:
                    base_legs_cands.append(cid)
            main_cards.extend([cid] * tot)

    # ── Resolução Inteligente de Equipamentos ─────────────
    def has_arcane_barrier(cid, meta):
        text = str(meta.get("text", "")).lower()
        name = str(meta.get("name", "")).lower()
        keywords = str(meta.get("keywords", "")).lower()
        return bool(
            meta.get("has_arcane_barrier")
            or "arcane barrier" in text
            or "spellvoid" in text
            or "spellvoid" in name
            or "quell" in text
            or "ward" in text
            or "arcane_barrier" in keywords
            or "spellvoid" in keywords
            or "nullrune" in cid
            or "nullrune" in name
        )

    def score_equipment(cid, is_arcane):
        meta = get_card_meta(cid)
        is_ab = has_arcane_barrier(cid, meta)
        defense = int(meta.get("defense", 0) or 0)
        score = float(defense) * 4.0
        text = str(meta.get("text", "")).lower()
        keywords = str(meta.get("keywords", "")).lower()

        # Keywords de durabilidade e mitigação repetível
        if "battleworn" in keywords or "battleworn" in text:
            score += 5.0
        elif "temper" in keywords or "temper" in text:
            score += 4.0

        if is_arcane:
            if is_ab:
                score += 35.0
        else:
            if is_ab and defense == 0:
                score -= 60.0  # Sem dano arcano, equipamento com 0 de defesa física é inútil
            elif is_ab:
                score -= 10.0  # Prefere equipamentos focados em combate físico

        if "providence" in cid:
            score += 12.0
        elif "tunic" in cid:
            score += 6.0

        try:
            from ai.equipment_learning import get_equipment_learning_engine
            mult = get_equipment_learning_engine().get_equipment_multiplier(hero or "generic", cid)
            score *= float(mult)
        except Exception:
            pass

        return score

    def pick_best_equip(cands, is_arcane):
        if not cands: return None
        if len(cands) == 1: return cands[0]
        return max(cands, key=lambda c: score_equipment(c, is_arcane))

    # Filter out Evo bases if needed, but normally they just exist in the cands
    if base_head_cands:
        head = pick_best_equip(base_head_cands, is_arcane)
        inv.extend([c for c in base_head_cands if c != head])
    if base_chest_cands:
        chest = pick_best_equip(base_chest_cands, is_arcane)
        inv.extend([c for c in base_chest_cands if c != chest])
    if base_arms_cands:
        arms = pick_best_equip(base_arms_cands, is_arcane)
        inv.extend([c for c in base_arms_cands if c != arms])
    if base_legs_cands:
        legs = pick_best_equip(base_legs_cands, is_arcane)
        inv.extend([c for c in base_legs_cands if c != legs])
        
    if head in main_cards: main_cards.remove(head)
    if chest in main_cards: main_cards.remove(chest)
    if arms in main_cards: main_cards.remove(arms)
    if legs in main_cards: main_cards.remove(legs)

    # ── Resolução de Quivers (Aljavas de Ranger) ───────────────────────────────
    if raw_quivers:
        quiver = raw_quivers[0]
        inv.extend(raw_quivers[1:])

    if not hero:
        hero = "ira_crimson_haze"

    # ── Resolução Legal de Armas e Mãos (FaB CR 2.8.2 e CR 3.0) ────────────────
    w_2h = []
    w_1h = []
    offhands = []

    for cid in raw_weapon_candidates:
        meta = get_card_meta(cid)
        slot = meta.get("slot", "")
        subtype = str(meta.get("subtype", "")).lower()
        is_1h = bool(meta.get("is1h", False))
        is_off = (slot == "Off-Hand" or "off-hand" in subtype or "shield" in subtype)
        if is_off:
            offhands.append(cid)
        elif is_1h:
            w_1h.append(cid)
        else:
            w_2h.append(cid)

    def score_offhand(cid, is_arcane):
        meta = get_card_meta(cid)
        defense = int(meta.get("defense", 0) or 0)
        is_ab = has_arcane_barrier(cid, meta)
        score = float(defense) * 4.0
        if is_arcane and is_ab:
            score += 30.0
        text = str(meta.get("text", "")).lower()
        if "frostbite" in text or "seismic" in text or "damage" in text:
            score += 5.0
        if "stalagmite" in cid:
            score += 6.0
        return score

    chosen_weapons = []
    if w_2h and is_fatigue and not is_arcane:
        chosen_weapons = [w_2h[0]]
    elif w_1h and offhands:
        best_off = max(offhands, key=lambda off: score_offhand(off, is_arcane))
        chosen_weapons = [w_1h[0], best_off]
    elif len(w_1h) >= 2:
        chosen_weapons = [w_1h[0], w_1h[1]]
    elif w_2h:
        chosen_weapons = [w_2h[0]]
    elif w_1h:
        chosen_weapons = [w_1h[0]]
    elif offhands:
        best_off = max(offhands, key=lambda off: score_offhand(off, is_arcane))
        chosen_weapons = [best_off]

    weapons = chosen_weapons
    for cid in raw_weapon_candidates:
        if cid not in weapons:
            inv.append(cid)

    equipped_arcane_count = 0
    if is_arcane:
        equip_slots = {"Head": head, "Chest": chest, "Arms": arms, "Legs": legs}
        new_inv = []
        for item in inv:
            meta = get_card_meta(item)
            slot = meta.get("slot", "")
            if slot in equip_slots and has_arcane_barrier(item, meta):
                old_item = equip_slots[slot]
                if not old_item or score_equipment(item, True) > score_equipment(old_item, True):
                    if old_item:
                        new_inv.append(old_item)
                    equip_slots[slot] = item
                else:
                    new_inv.append(item)
            else:
                new_inv.append(item)
        head, chest, arms, legs = equip_slots.get("Head", ""), equip_slots.get("Chest", ""), equip_slots.get("Arms", ""), equip_slots.get("Legs", "")
        inv = new_inv

        for eq in [head, chest, arms, legs] + weapons:
            if eq and has_arcane_barrier(eq, get_card_meta(eq)):
                equipped_arcane_count += 1

    flat_deck = main_cards
    if len(flat_deck) > min_main:
        def card_score(cid):
            meta = get_card_meta(cid)
            pitch = int(meta.get("pitch", 0)) if str(meta.get("pitch", 0)).isdigit() else 0
            defense = int(meta.get("defense", 0)) if str(meta.get("defense", 0)).isdigit() else 0
            power = int(meta.get("power", 0)) if str(meta.get("power", 0)).isdigit() else 0
            text = str(meta.get("text", "")).lower()
            name = str(meta.get("name", "")).lower()
            cid_low = cid.lower()
            ctype = str(meta.get("type", "")).upper()

            tech_delta = 0.0
            is_mismatched_tech = False
            if any(k in cid_low for k in ("soul_cleaver", "soul_reaping", "pierce_reality")):
                tech_delta += 50.0 if is_light else -50.0
                if not is_light:
                    is_mismatched_tech = True
            if any(k in cid_low for k in ("dam_the_shadowake", "lay_to_rest")):
                tech_delta += 50.0 if is_shadow else -50.0
                if not is_shadow:
                    is_mismatched_tech = True

            is_anti_arcane = (
                "arcane barrier" in text
                or "spellvoid" in text
                or ("prevent" in text and "arcane" in text)
                or "oasis_respite" in cid_low or "oasis respite" in name
                or "peace_of_mind" in cid_low or "peace of mind" in name
            )
            if is_anti_arcane:
                tech_delta += 40.0 if is_arcane else -30.0
                if not is_arcane:
                    is_mismatched_tech = True

            engine_bonus = 12.0 if (ctype in ("A", "I") and power == 0 and not is_mismatched_tech) else 0.0
            pitch_val = 4.0 if pitch == 3 else max(0.0, float(3 - pitch))

            if is_arcane:
                if equipped_arcane_count >= 2 and pitch == 3:
                    return 100.0 + power + defense + tech_delta + engine_bonus
                if pitch == 3:
                    return (defense * 2.0) + power + tech_delta + engine_bonus
            elif is_fatigue:
                return (defense * 10.0) + (power * 2.0) + (5.0 if pitch == 3 else 0.0) + tech_delta + engine_bonus

            return float(power + defense) + pitch_val + tech_delta + engine_bonus

        flat_deck.sort(key=card_score, reverse=True)
        inv.extend(flat_deck[min_main:])
        flat_deck = flat_deck[:min_main]
    elif len(flat_deck) < min_main:
        needed = min_main - len(flat_deck)
        deck_inv = [
            i for i in inv
            if get_card_meta(i).get("slot", "Deck") == "Deck"
            and "D" not in str(get_card_meta(i).get("type", "")).split(",")
            and "demi-hero" not in str(get_card_meta(i).get("subtype", "")).lower()
        ]
        if len(deck_inv) >= needed:
            flat_deck.extend(deck_inv[:needed])
            for c in deck_inv[:needed]:
                inv.remove(c)

    sub_obj = {
        "hero": hero,
        "head": head,
        "chest": chest,
        "arms": arms,
        "legs": legs,
        "hands": weapons,
        "deck": flat_deck,
        "inventory": inv
    }
    if quiver:
        sub_obj["quiver"] = quiver

    return sub_obj
