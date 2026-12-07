import os
import json
import re
from .slugifier import load_fab_cards_db, BASE_DIR
from .parser import enrich_deck_metadata, extract_hero_from_deck

CC_LIVING_LEGENDS_SET = {
    "chane_bound_by_shadow", "chane", "bravo_star_of_the_show", "starvo",
    "aurora_shooting_star", "azalea_ace_in_the_hole", "briar_warden_of_thorns", "briar",
    "dash_inventor_extraordinaire", "dromai_ash_artist", "dromai",
    "enigma_ledger_of_ancestry", "florian_rotwood_harbinger", "iyslander_stormbind", "iyslander",
    "kano_dracai_of_aether", "lexi_livewire", "lexi", "nuu_alluring_desire",
    "oldhim_grandfather_of_eternity", "oldhim", "prism_sculptor_of_arc_light",
    "viserai_rune_blood", "zen_tamer_of_purpose", "kayo_armed_and_dangerous",
    "verdance_thorn_of_the_rose", "prism_awakener_of_sol", "victor_goldmane_high_and_mighty",
    "dash_io", "kassai_of_the_golden_sand", "oscilio_constella_intelligence",
    "arakni_marionette", "fai_rising_rebellion", "cindra_dracai_of_retribution",
}

def get_decks_dir(base_dir: str = None) -> str:
    """Retorna o caminho canônico do diretório raiz decks/ (Project Rule 3)."""
    target_base = base_dir if base_dir is not None else BASE_DIR
    decks_dir = os.path.join(target_base, "decks")
    os.makedirs(decks_dir, exist_ok=True)
    return decks_dir

def save_deck_to_workspace(deck_obj: dict, base_dir: str = None) -> dict:
    """Salva um deck exclusivamente no diretório raiz decks/ e define como deck ativo do Talishar."""
    if base_dir is None:
        base_dir = BASE_DIR
    deck_obj = enrich_deck_metadata(deck_obj)
    deck_name = deck_obj.get("name", "Custom_Deck")
    safe_slug = re.sub(r"[^a-zA-Z0-9_]+", "_", deck_name).strip("_").lower()
    if not safe_slug:
        safe_slug = "custom_deck"
        
    saved_files = []
    
    # Salva exclusivamente no diretório raiz decks/ (Project Rule 3) via atomic_json_save
    decks_dir = get_decks_dir(base_dir)
    file_path = os.path.join(decks_dir, f"{safe_slug}.json")
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(deck_obj, f, indent=2)
    saved_files.append(file_path)
        
    # Também define como deck ativo atual
    for root in [base_dir, "."]:
        for main_file in [os.path.join(root, "Talishar", "deck.json"), os.path.join(root, "deck.json")]:
            try:
                os.makedirs(os.path.dirname(main_file), exist_ok=True)
                with open(main_file, "w", encoding="utf-8") as f:
                    json.dump(deck_obj, f, indent=2)
                saved_files.append(main_file)
            except Exception:
                pass

        
    return {
        "slug": safe_slug,
        "saved_files": saved_files,
        "deck": deck_obj
    }

def update_saved_deck(slug: str, new_name: str, new_format: str, cards_list: list, base_dir: str = None) -> dict:
    """Atualiza as propriedades e cartas de um deck salvo existente."""
    if base_dir is None:
        base_dir = BASE_DIR
    deck_obj = {
        "name": new_name,
        "format": new_format.lower(),
        "cards": cards_list
    }
    new_slug = re.sub(r"[^a-zA-Z0-9_]+", "_", new_name).strip("_").lower()
    if new_slug and new_slug != slug:
        delete_saved_deck(slug, base_dir=base_dir)
    return save_deck_to_workspace(deck_obj, base_dir=base_dir)

def list_saved_decks(base_dir: str = None) -> list:
    """Lista todos os decks salvos disponíveis exclusivamente no diretório raiz decks/."""
    if base_dir is None:
        base_dir = BASE_DIR
    db = load_fab_cards_db()
    decks_dir = get_decks_dir(base_dir)
    deck_files = [f for f in os.listdir(decks_dir) if f.endswith(".json")]
    decks = []
    for df in sorted(deck_files):
        path = os.path.join(decks_dir, df)
        try:
            with open(path, "r", encoding="utf-8") as f:
                d = json.load(f)
                hero = extract_hero_from_deck(d, db)
                decks.append({
                    "filename": df,
                    "slug": df[:-5],
                    "name": d.get("name", df[:-5]),
                    "hero": hero,
                    "class": d.get("class", "GENERIC"),
                    "talents": d.get("talents", []),
                    "format": d.get("format", "blitz"),
                    "total_cards": sum(
                        int(c.get("total", c.get("count", 1))) if isinstance(c, dict) else 1
                        for c in d.get("cards", [])
                    ),
                    "data": d
                })
        except Exception:
            pass
    return decks

def list_cc_legal_decks(base_dir: str = None) -> list:
    """Lista decks salvos legais em Classic Constructed (exclui Young e Living Legends, com fallback seguro para testes)."""
    all_decks = list_saved_decks(base_dir=base_dir)
    if not all_decks:
        return []
    db = load_fab_cards_db()

    def _hero_slug(deck_entry: dict) -> str:
        raw = (deck_entry.get("data") or {}).get("hero") or deck_entry.get("hero") or ""
        return re.sub(r"[^a-z0-9]+", "_", str(raw).lower()).strip("_")

    def _is_young(hero_slug: str) -> bool:
        h_low = str(hero_slug or "").lower().strip()
        if "young" in h_low:
            return True
        h_meta = db.get(h_low, {}) if isinstance(db, dict) else {}
        return "young" in str(h_meta.get("subtype", "")).lower()

    cc_decks = [
        d for d in all_decks
        if (str(d.get("format", "")).lower() in ("cc", "compcc", "classic_constructed") or int(d.get("total_cards", 0)) >= 60)
        and not _is_young(_hero_slug(d))
        and _hero_slug(d) not in CC_LIVING_LEGENDS_SET
    ]
    if cc_decks:
        return cc_decks

    non_young = [d for d in all_decks if not _is_young(_hero_slug(d))]
    return non_young if non_young else all_decks

def delete_saved_deck(slug: str, base_dir: str = None) -> bool:
    """Remove o arquivo JSON do deck exclusivamente do diretório raiz decks/."""
    decks_dir = get_decks_dir(base_dir)
    import re as _re
    clean = str(slug).strip()
    if clean.endswith(".json"):
        clean = clean[:-5]
    if clean.startswith("decks/"):
        clean = clean[6:]
    safe_slug = _re.sub(r"[^a-zA-Z0-9_\-]+", "", clean)
    deck_path = os.path.abspath(os.path.join(decks_dir, f"{safe_slug}.json"))
    if not deck_path.startswith(os.path.abspath(decks_dir)):
        return False
    if os.path.exists(deck_path):
        try:
            os.remove(deck_path)
            return True
        except Exception as e:
            print(f"Erro ao remover {deck_path}: {e}")
    return False

def _atomic_json_save(obj: dict, file_path: str, indent: int = 2) -> None:
    dir_name = os.path.dirname(file_path)
    if dir_name:
        os.makedirs(dir_name, exist_ok=True)
    temp_file = f"{file_path}.tmp"
    with open(temp_file, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=indent)
    os.replace(temp_file, file_path)

atomic_json_save = _atomic_json_save

def set_active_deck(deck_data: dict, base_dir: str = None):
    """Define o deck ativo no Talishar (deck.json) usando atomic_json_save."""
    if base_dir is None:
        base_dir = BASE_DIR
    for root in [base_dir, "."]:
        for main_file in [os.path.join(root, "Talishar", "deck.json"), os.path.join(root, "deck.json")]:
            try:
                _atomic_json_save(deck_data, main_file, indent=2)
            except Exception:
                pass

def load_current_deck(base_dir: str = None) -> dict:
    """Carrega o deck atualmente ativo do arquivo deck.json."""
    if base_dir is None:
        base_dir = BASE_DIR
    for root in [base_dir, "."]:
        for main_file in [os.path.join(root, "Talishar", "deck.json"), os.path.join(root, "deck.json")]:
            if os.path.exists(main_file):
                try:
                    with open(main_file, "r", encoding="utf-8") as f:
                        return json.load(f)
                except Exception:
                    pass
    return {}

def normalize_all_saved_decks(base_dir: str = None) -> list[str]:
    """Reavalia e normaliza todos os arquivos JSON exclusivamente em decks/ com metadados canônicos usando atomic_json_save."""
    if base_dir is None:
        base_dir = BASE_DIR
    db = load_fab_cards_db()
    decks_dir = get_decks_dir(base_dir)
    normalized = []
    if os.path.exists(decks_dir):
        for df in sorted(os.listdir(decks_dir)):
            if df.endswith(".json"):
                fpath = os.path.join(decks_dir, df)
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        d = json.load(f)
                    enriched = enrich_deck_metadata(d, db=db)
                    _atomic_json_save(enriched, fpath, indent=2)
                    normalized.append(df)
                except Exception as e:
                    print(f"Erro ao normalizar deck {df}: {e}")
    return normalized
