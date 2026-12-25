from .slugifier import load_fab_cards_db
from .repository import CC_LIVING_LEGENDS_SET

CC_BANNED_CARDS_SET = {
    "tome_of_fyendal_yellow", "drone_of_brutality_red", "drone_of_brutality_yellow", "drone_of_brutality_blue",
    "tome_of_aetherwind_red", "art_of_war_yellow", "plunder_run_red", "plunder_run_yellow", "plunder_run_blue",
    "bloodsheath_skeleta", "cash_in_yellow", "luminaris", "tome_of_divinity_yellow", "galaxxi_black",
    "stubby_hammerers", "belittle_red", "belittle_yellow", "belittle_blue", "awakening_blue",
    "ball_lightning_red", "ball_lightning_yellow", "ball_lightning_blue", "duskblade", "crown_of_seeds",
    "voltaire_strike_twice", "rosetta_thorn", "winters_wail", "storm_of_sandikai", "tome_of_firebrand_red",
    "krakens_aethervein", "berserk_yellow", "bonds_of_ancestry_yellow", "bonds_of_ancestry_blue",
    "orihon_of_mystic_tenets_blue", "high_octane_red", "count_your_blessings_blue", "nebula_blade",
    "cosmo_scroll_of_ancestral_tapestry", "tiger_taming_khakkara", "star_fall", "count_your_blessings_red",
    "count_your_blessings_yellow", "beckoning_mistblade", "teklo_plasma_pistol", "death_dealer",
    "bonds_of_agony_blue", "golden_tipple_red", "golden_tipple_yellow", "plume_of_evergrowth",
    "orb_weaver_spinneret_yellow", "orb_weaver_spinneret_blue", "chart_the_high_seas_blue",
    "wrath_of_retribution_red", "entwine_lightning_red", "entwine_lightning_yellow", "entwine_lightning_blue",
    "crucible_of_aetherweave", "rotwood_reaper", "mandible_claw", "staff_of_verdant_shoots",
    "electromagnetic_somersault_red", "electromagnetic_somersault_yellow", "channel_lightning_valley_yellow",
    "phantom_tidemaw_blue", "reaping_blade", "volzar_the_lightning_rod", "luminaris_celestial_fury",
    "luminaris_angels_glow", "remembrance_yellow", "millers_grindstone", "zephyr_needle",
    "symbiosis_shot", "cintari_saber", "cintari_saber_r",
}

def validate_deck_against_db(deck_obj: dict) -> tuple[bool, list[str], dict]:
    """Valida minuciosamente um deck contra a base de cartas suportadas pelo Talishar.
    
    Verifica:
    - Existência e suporte de todas as cartas no DB do Talishar;
    - Validação estrita do Herói (presença única, jovem para Blitz, adulto para CC);
    - Formato (Classic Constructed min 60 cartas no deck, Blitz min 40 cartas);
    - Limites de cópias de cartas (máx 3 em CC, máx 2 em Blitz, máx 1 para Herói);
    - Slots de equipamentos (Head, Chest, Arms, Legs, Weapon 1H/2H, Off-Hand, Equipment).
    """
    db = load_fab_cards_db()
    cards = deck_obj.get("cards", [])
    fmt = deck_obj.get("format", "cc").lower()
    
    errors = []
    missing_cards = []
    heroes = []
    slots = {
        "Hero": [],
        "Head": [],
        "Chest": [],
        "Arms": [],
        "Legs": [],
        "Weapon": [],
        "Off-Hand": [],
        "Equipment": [],
        "Deck": []
    }
    
    total_deck_cards = 0
    card_totals = {}
    
    # 1. Agregação e categorização de slots
    for c in cards:
        cid = c.get("identifier", "") if isinstance(c, dict) else str(c)
        tot = int(c.get("count", c.get("total", 1))) if isinstance(c, dict) else 1
        
        if not cid:
            continue
            
        card_totals[cid] = card_totals.get(cid, 0) + tot
        
        if cid not in db:
            missing_cards.append(cid)
        else:
            meta = db[cid]
            slot = meta.get("slot", "Deck")
            ctype = str(meta.get("type", ""))
            subtype_low = str(meta.get("subtype", "")).lower()
            is_demi_hero = slot == "Demi-Hero" or "D" in ctype.split(",") or "demi-hero" in subtype_low
            if slot == "Hero" or ctype == "C":
                heroes.append(cid)
                slots["Hero"].append(cid)
            elif is_demi_hero:
                slots.setdefault("Demi-Hero", []).append((cid, tot))
            elif slot in ("Head", "Chest", "Arms", "Legs", "Weapon", "Off-Hand", "Equipment"):
                slots[slot].append((cid, tot))
            else:
                slots["Deck"].append((cid, tot))
                total_deck_cards += tot
                
    # 2. Cartas não suportadas
    if missing_cards:
        errors.append(f"Cartas não suportadas pelo Talishar: {', '.join(sorted(set(missing_cards)))}")
        
    # 3. Validação estrita de Herói
    if not heroes:
        errors.append("Nenhum Herói reconhecido no deck. Certifique-se de incluir a linha do Herói (ex: 'Hero: Betsy').")
    elif len(set(heroes)) > 1:
        errors.append(f"Múltiplos heróis diferentes detectados no deck: {', '.join(sorted(set(heroes)))}.")
    else:
        hero_id = heroes[0]
        hero_meta = db.get(hero_id, {})
        hero_count = card_totals.get(hero_id, 1)
        if hero_count > 1:
            errors.append(f"Herói '{hero_id}' possui mais de 1 cópia ({hero_count}).")
            
        subtype_low = str(hero_meta.get("subtype", "")).lower()
        is_young_hero = "young" in subtype_low
        
        if fmt in ("cc", "compcc") and is_young_hero:
            errors.append(f"Herói Jovem ('{hero_meta.get('name', hero_id)}') não é permitido no formato Classic Constructed (CC). Utilize a versão Adulta.")
        elif fmt in ("cc", "compcc") and hero_id.lower() in CC_LIVING_LEGENDS_SET:
            errors.append(f"Herói '{hero_meta.get('name', hero_id)}' atingiu status Living Legend e não é permitido em Classic Constructed (CC).")
        elif fmt == "blitz" and not is_young_hero and hero_meta:
            errors.append(f"Herói Adulto ('{hero_meta.get('name', hero_id)}') não é permitido no formato BLITZ. Utilize a versão Jovem (Young).")
            
    # 4. Limites de cópias de cartas por formato, cartas banidas e equipamentos lendários
    max_copies = 2 if fmt == "blitz" else 3
    for cid, tot in card_totals.items():
        if cid in heroes:
            continue
        if fmt in ("cc", "compcc") and cid.lower() in CC_BANNED_CARDS_SET:
            errors.append(f"Carta '{cid}' é banida no formato Classic Constructed (CC).")
        meta = db.get(cid, {})
        slot = meta.get("slot", "Deck")
        # Base Evos (subtype 'Base' ou slot 'Equipment' com Base) podem ter múltiplas cópias
        subtype = str(meta.get("subtype", ""))
        is_legendary_eq = (
            str(meta.get("rarity", "")).upper() == "L"
            or (slot in ("Head", "Chest", "Arms", "Legs", "Equipment") and "base" not in subtype.lower())
        )
        if is_legendary_eq and tot > 1:
            errors.append(f"Equipamento Lendário '{cid}' permite no máximo 1 cópia ({tot} cópias).")
        elif tot > max_copies:
            errors.append(f"Carta '{cid}' excede o limite de {max_copies} cópias para o formato {fmt.upper()} ({tot} cópias).")

    # 5. Tamanho mínimo e máximo do deck
    min_deck = 60 if fmt in ("cc", "compcc") else 40
    if total_deck_cards < min_deck:
        errors.append(f"Quantidade de cartas de Deck principal ({total_deck_cards}) abaixo do mínimo exigido para o formato {fmt.upper()} ({min_deck} cartas).")
    total_non_hero_cards = sum(tot for cid, tot in card_totals.items() if cid not in heroes)
    max_total = 80 if fmt in ("cc", "compcc") else (52 if fmt == "blitz" else None)
    if max_total is not None and total_non_hero_cards > max_total:
        errors.append(f"Total de cartas ({total_non_hero_cards}) excede o máximo permitido para o formato {fmt.upper()} ({max_total} cartas).")

    # 6. Validação de slots de equipamentos e armas
    total_equipment_pieces = (
        len(slots["Head"]) + len(slots["Chest"]) + len(slots["Arms"]) +
        len(slots["Legs"]) + len(slots["Equipment"])
    )
    total_weapons = len(slots["Weapon"]) + len(slots["Off-Hand"])
    
    if total_equipment_pieces == 0 and total_weapons == 0 and not missing_cards:
        errors.append("Deck não possui nenhum equipamento ou arma cadastrada.")
        
    is_valid = len(errors) == 0
    return is_valid, errors, {
        "heroes": heroes,
        "slots": slots,
        "total_deck_cards": total_deck_cards,
        "missing_cards": list(set(missing_cards))
    }
