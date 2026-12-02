"""
ai/mcts/world_generator.py
==========================
Geração de mundos determinizados para ISMCTS com amostragem Deck-Aware.
"""

import os
import random
from typing import Dict, Any, List, Optional, Tuple

from ai.logger import get_logger

logger = get_logger("mcts")

_CARD_DB_CACHE: Optional[Dict[str, Any]] = None


def _get_card_db() -> Dict[str, Any]:
    """Retorna o banco de dados oficial de cartas em cache."""
    global _CARD_DB_CACHE
    if _CARD_DB_CACHE is None:
        possible_paths = [
            "data/fab_cards_db.json",
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data", "fab_cards_db.json"),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "fab_cards_db.json"),
        ]
        db_path = None
        for p in possible_paths:
            if os.path.exists(p):
                db_path = p
                break

        if db_path and os.path.exists(db_path):
            try:
                import json
                with open(db_path, "r", encoding="utf-8") as f:
                    _CARD_DB_CACHE = json.load(f)
            except Exception as e:
                logger.warning(f"Erro ao carregar card_db de {db_path}: {e}")
                _CARD_DB_CACHE = {}
        else:
            _CARD_DB_CACHE = {}
    return _CARD_DB_CACHE


from collections.abc import Mapping

_LEGENDARY_SLUGS = (
    "heart_of_fyendal", "eye_of_ophidia", "arknight_shard", "korshem",
    "grandeur_of_valahai", "blood_of_the_dracai", "plague_hive",
    "pulse_of_isenloft", "pulse_of_volthaven", "pulse_of_candlehold",
    "doomsday", "eclipse", "singularity", "construct_nitro_mechanoid",
)


def _is_legendary_card(c_slug: str, c_obj: Any = None, db_meta: Any = None) -> bool:
    slug = str(c_slug or "").lower().strip()
    if "legendary" in slug or any(k in slug for k in _LEGENDARY_SLUGS):
        return True
    for meta in (c_obj, db_meta):
        if isinstance(meta, Mapping):
            if meta.get("legendary") or meta.get("is_legendary"):
                return True
            if "legendary" in str(meta.get("rarity", "")).lower():
                return True
            if "legendary" in str(meta.get("keywords", "")).lower():
                return True
            if "gem" in str(meta.get("subtype", "")).lower():
                return True
    return False


def _normalize_card_entry(card: Any, card_db: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    if isinstance(card, Mapping):
        c_slug = str(card.get("cardNumber") or card.get("name") or card.get("id") or "").lower().strip()
        meta = card_db.get(c_slug, {}) if (card_db and c_slug) else {}
        norm = dict(card)
        if not norm.get("cardNumber") and c_slug:
            norm["cardNumber"] = c_slug
        if "pitch" not in norm:
            norm["pitch"] = int(meta.get("pitch", 1) or 1) if isinstance(meta, Mapping) else 1
        if "power" not in norm:
            norm["power"] = int(meta.get("power", 3) or 3) if isinstance(meta, Mapping) else 3
        if "defense" not in norm:
            norm["defense"] = int(meta.get("defense", 2) or 2) if isinstance(meta, Mapping) else 2
        if "action" not in norm:
            norm["action"] = 27
        return c_slug, norm
    c_slug = str(card or "").lower().strip()
    meta = card_db.get(c_slug, {}) if (card_db and c_slug) else {}
    norm = {
        "cardNumber": c_slug or "generic_red",
        "pitch": int(meta.get("pitch", 1) or 1) if isinstance(meta, Mapping) else 1,
        "power": int(meta.get("power", 3) or 3) if isinstance(meta, Mapping) else 3,
        "defense": int(meta.get("defense", 2) or 2) if isinstance(meta, Mapping) else 2,
        "action": 27,
    }
    return c_slug, norm


def _resolve_opp_hand_count(state: Mapping[str, Any], opp_hand_count: Optional[int] = None) -> int:
    if opp_hand_count is not None:
        return int(opp_hand_count)
    opp_hand = state.get("opponentHand", [])
    if isinstance(opp_hand, (list, tuple)) and len(opp_hand) > 0:
        return len(opp_hand)
    raw_count = state.get("opponentHandCount")
    if raw_count is None:
        raw_count = state.get("theirHandCount", 4)
    return int(raw_count) if raw_count is not None else 4


def _build_infostate_pool_and_pitch_updates(
    state: Mapping[str, Any],
    opp_hand_count: int,
    rng: Any,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], bool, Dict[str, Any]]:
    """
    Constrói o pool de cartas do oponente respeitando:
      (a) Deduplicação de cópias vistas em opponentDiscard, opponentBanish e opponentPitch
          (max_copies = 2 em Blitz/Young, 3 em CC, 1 para lendárias);
      (b) Pitch Stack Tracking quando opponentDeckCount <= len(pitch_history).
    """
    card_db = _get_card_db()
    initial_load = state.get("initialLoad", {})
    opp_hero = str(
        state.get(
            "opponentHero",
            state.get(
                "theirCharacter",
                initial_load.get("theirHeroName", "") if isinstance(initial_load, Mapping) else "",
            ),
        )
        or ""
    ).lower()

    hero_meta = card_db.get(opp_hero, {}) if (card_db and opp_hero) else {}
    fmt = str(state.get("format", "cc") or "cc").lower()
    is_young = bool(
        state.get("is_young")
        or (isinstance(hero_meta, Mapping) and hero_meta.get("is_young"))
        or (isinstance(hero_meta, Mapping) and "young" in str(hero_meta.get("subtype", "")).lower())
    )
    default_max_copies = 2 if ("blitz" in fmt or is_young) else 3

    opp_discard = list(state.get("opponentDiscard", state.get("theirDiscard", ())) or ())
    opp_banish = list(state.get("opponentBanish", state.get("theirBanish", ())) or ())
    opp_pitch = list(state.get("opponentPitch", state.get("theirPitch", ())) or ())

    seen_counts: Dict[str, int] = {}
    seen_templates: Dict[str, Dict[str, Any]] = {}
    for c in opp_discard + opp_banish + opp_pitch:
        c_slug, c_dict = _normalize_card_entry(c, card_db)
        if c_slug:
            seen_counts[c_slug] = seen_counts.get(c_slug, 0) + 1
            if c_slug not in seen_templates:
                seen_templates[c_slug] = c_dict

    opp_deck_pool: List[Dict[str, Any]] = []
    for c_slug, count in seen_counts.items():
        c_dict = seen_templates[c_slug]
        db_meta = card_db.get(c_slug, {}) if card_db else {}
        max_c = 1 if _is_legendary_card(c_slug, c_dict, db_meta) else default_max_copies
        rem = max(0, max_c - count)
        for _ in range(rem):
            opp_deck_pool.append(dict(c_dict))

    class_cards: List[Dict[str, Any]] = []
    if card_db and opp_hero:
        opp_class = str(state.get("opponentClass", state.get("theirClass", "")) or "").lower()
        if not opp_class and isinstance(hero_meta, Mapping):
            opp_class = str(hero_meta.get("class", "") or "").lower()

        for c_slug, meta in card_db.items():
            if not isinstance(meta, dict) or c_slug in seen_counts:
                continue
            c_class = str(meta.get("class", "")).lower()
            c_slot = str(meta.get("slot", "")).lower()
            if c_slot == "deck" or not c_slot:
                is_match = False
                if opp_class and opp_class in c_class:
                    is_match = True
                elif "generic" in c_class:
                    is_match = True
                elif opp_hero and opp_hero in c_slug.lower():
                    is_match = True

                if is_match:
                    class_cards.append({
                        "cardNumber": c_slug,
                        "pitch": int(meta.get("pitch", 1) or 1),
                        "power": int(meta.get("power", 3) or 3),
                        "defense": int(meta.get("defense", 2) or 2),
                        "action": 27,
                    })

    if class_cards:
        opp_deck_pool.extend(rng.sample(class_cards, min(len(class_cards), 20)))

    generic_cards = [
        {"cardNumber": "generic_red",    "pitch": 1, "power": 4, "defense": 2, "action": 27},
        {"cardNumber": "generic_yellow", "pitch": 2, "power": 3, "defense": 3, "action": 27},
        {"cardNumber": "generic_blue",   "pitch": 3, "power": 2, "defense": 3, "action": 27},
    ]
    target_pool_size = max(opp_hand_count, 9)
    while len(opp_deck_pool) < target_pool_size:
        opp_deck_pool.extend(generic_cards)

    # Pitch Stack Tracking
    raw_pitch_history = state.get("opponentPitchHistory") or state.get("opponentPitch") or state.get("theirPitch") or ()
    pitch_history: List[Dict[str, Any]] = []
    if isinstance(raw_pitch_history, (list, tuple)):
        for c in raw_pitch_history:
            c_slug, c_dict = _normalize_card_entry(c, card_db)
            # Descarta do pitch stack se já esgotou no discard/banish
            discard_banish_seen = 0
            for db_c in opp_discard + opp_banish:
                db_slug, _ = _normalize_card_entry(db_c, card_db)
                if db_slug == c_slug:
                    discard_banish_seen += 1
            db_meta = card_db.get(c_slug, {}) if card_db else {}
            max_c = 1 if _is_legendary_card(c_slug, c_dict, db_meta) else default_max_copies
            if discard_banish_seen < max_c:
                pitch_history.append(c_dict)

    opp_deck_count_raw = state.get("opponentDeckCount", state.get("theirDeckCount"))
    in_pitch_stack = False
    if pitch_history and opp_deck_count_raw is not None:
        try:
            in_pitch_stack = int(opp_deck_count_raw) <= len(pitch_history)
        except (ValueError, TypeError):
            in_pitch_stack = False

    pitch_updates: Dict[str, Any] = {}
    player_pitch = state.get("playerPitch")
    if player_pitch:
        pitch_seq = tuple(player_pitch) if isinstance(player_pitch, (list, tuple)) else ()
        if pitch_seq:
            pitch_updates["playerDeckBottom"] = pitch_seq
            if "playerDeck" in state and isinstance(state.get("playerDeck"), (list, tuple)):
                pitch_updates["playerDeck"] = tuple(state.get("playerDeck")) + pitch_seq

    if opp_pitch:
        opp_pitch_seq = tuple(opp_pitch)
        if opp_pitch_seq:
            pitch_updates["opponentDeckBottom"] = opp_pitch_seq

    return opp_deck_pool, pitch_history, in_pitch_stack, pitch_updates


def _sample_hand_for_world(
    opp_hand_count: int,
    opp_deck_pool: List[Dict[str, Any]],
    pitch_history: List[Dict[str, Any]],
    in_pitch_stack: bool,
    rng: Any,
) -> List[Dict[str, Any]]:
    if opp_hand_count <= 0:
        return []
    if in_pitch_stack and pitch_history:
        early_cycle = list(pitch_history[:opp_hand_count])
        sampled = rng.sample(early_cycle, min(opp_hand_count, len(early_cycle)))
        if len(sampled) < opp_hand_count:
            rem_needed = opp_hand_count - len(sampled)
            sampled.extend(rng.sample(opp_deck_pool, min(rem_needed, len(opp_deck_pool))))
        return sampled
    return rng.sample(opp_deck_pool, min(opp_hand_count, len(opp_deck_pool)))


def resample_from_infostate(
    state: Dict[str, Any],
    rng: Optional[random.Random] = None,
) -> Any:
    """
    Amostra 1 mundo determinizado (ImmutableGameState) a partir do Information State atual.
    Respeita os limites de cópias de Classic Constructed / Blitz / Legendary e Pitch Stack Tracking.
    """
    from ai.mcts.state import ImmutableGameState

    _rng = rng if rng is not None else random
    opp_hand_count = _resolve_opp_hand_count(state)
    opp_deck_pool, pitch_history, in_pitch_stack, pitch_updates = _build_infostate_pool_and_pitch_updates(
        state=state,
        opp_hand_count=opp_hand_count,
        rng=_rng,
    )

    if opp_hand_count == 0:
        base = state if isinstance(state, ImmutableGameState) else ImmutableGameState(state)
        return base.replace(**pitch_updates) if pitch_updates else base

    sampled = _sample_hand_for_world(
        opp_hand_count=opp_hand_count,
        opp_deck_pool=opp_deck_pool,
        pitch_history=pitch_history,
        in_pitch_stack=in_pitch_stack,
        rng=_rng,
    )
    updates = {
        "opponentHand": tuple(sampled),
        "opponentHandCount": len(sampled),
        **pitch_updates,
    }
    base = state if isinstance(state, ImmutableGameState) else ImmutableGameState(state)
    return base.replace(**updates)


def generate_worlds(
    state: Dict[str, Any],
    opp_hand_count: Optional[int] = None,
    num_worlds: int = 4,
    player_id: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Gera `num_worlds` mundos determinizados com amostragem Deck-Aware,
    deduplicação de cópias vistas e suporte ao Pitch Stack.
    """
    from ai.mcts.state import ImmutableGameState

    opp_hand_count = _resolve_opp_hand_count(state, opp_hand_count)
    if opp_hand_count == 0:
        return [dict(state)]

    opp_deck_pool, pitch_history, in_pitch_stack, pitch_updates = _build_infostate_pool_and_pitch_updates(
        state=state,
        opp_hand_count=opp_hand_count,
        rng=random,
    )

    worlds = []
    for _ in range(num_worlds):
        sampled = _sample_hand_for_world(
            opp_hand_count=opp_hand_count,
            opp_deck_pool=opp_deck_pool,
            pitch_history=pitch_history,
            in_pitch_stack=in_pitch_stack,
            rng=random,
        )
        updates = {
            "opponentHand": tuple(sampled),
            "opponentHandCount": len(sampled),
            **pitch_updates,
        }
        if isinstance(state, ImmutableGameState):
            world = state.replace(**updates)
        else:
            world = ImmutableGameState(state).replace(**updates)
        worlds.append(world)

    return worlds
