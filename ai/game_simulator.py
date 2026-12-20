"""
ai/game_simulator.py
====================
Simulador determinístico de regras e transições de estado para Flesh and Blood.

Permite ao MCTS / ISMCTS projetar estados futuros reais nas folhas da árvore de busca,
simulando com precisão:
  - Consumo e geração de recursos (Pitch e Floating Resources)
  - Consumo e restauração de Pontos de Ação (Action Points / Go Again)
  - Resolução de combate (Poder de Ataque vs Bloqueio Esperado)
  - Cálculo de dano não bloqueado e perda de vida
  - Efeitos on-hit e redução de cartas na mão do oponente
  - Zonas de jogo (Mão, Arsenal, Pitch, Descarte, Banidas)
  - Vetorização do estado resultante (832 dimensões) para avaliação imediata pelo Value Head
"""

import os
import json
import numpy as np
from typing import Dict, Any, Tuple, List, Optional
from ai.model import FaBPolicyValueNetwork, STATE_DIM

_FAB_CARDS_DB: Optional[dict] = None
_FAB_CARD_SEMANTICS: Optional[dict] = None


def _get_cards_db() -> dict:
    global _FAB_CARDS_DB
    if _FAB_CARDS_DB is None:
        try:
            from config.settings import DATA_DIR
            db_path = DATA_DIR / "fab_cards_db.json"
            if db_path.exists():
                with open(db_path, "r", encoding="utf-8") as f:
                    _FAB_CARDS_DB = json.load(f)
        except Exception:
            pass
        if _FAB_CARDS_DB is None:
            _FAB_CARDS_DB = {}
    return _FAB_CARDS_DB


def _get_card_semantics() -> dict:
    global _FAB_CARD_SEMANTICS
    if _FAB_CARD_SEMANTICS is None:
        try:
            from config.settings import DATA_DIR
            sem_path = DATA_DIR / "fab_card_semantics.json"
            if sem_path.exists():
                with open(sem_path, "r", encoding="utf-8") as f:
                    _FAB_CARD_SEMANTICS = json.load(f)
        except Exception:
            pass
        if _FAB_CARD_SEMANTICS is None:
            _FAB_CARD_SEMANTICS = {}
    return _FAB_CARD_SEMANTICS


DANGEROUS_ON_HITS = {
    "crippling", "crush", "command_and_conquer", "red_in_the_ledger",
    "snatch", "mask_of_momentum", "bloodrot", "frailty", "inertia",
    "leave_no_witnesses", "surgical_extraction", "erase_face",
    "spitfire", "spinal_crush", "rightful_king", "hypothermia"
}

from ai.mcts.state import ImmutableGameState
from collections.abc import Mapping

_CARD_META_CACHE: Dict[Any, dict] = {}

class GameSimulator:
    """
    Motor de transição determinística para rollouts e expansão de folhas do MCTS.
    """

    @staticmethod
    def _safe_int(val, default=0):
        try:
            return int(val)
        except (ValueError, TypeError):
            return default

    @classmethod
    def extract_card_meta(cls, card: Any) -> dict:
        """
        Extrai metadados táticos e semânticos de uma carta consultando
        data/fab_cards_db.json e data/fab_card_semantics.json com cache O(1).
        """
        if isinstance(card, str):
            card_num = card.lower().strip()
            cache_key = card_num
            if cache_key in _CARD_META_CACHE:
                res = dict(_CARD_META_CACHE[cache_key])
                res["raw"] = card
                return res
        elif isinstance(card, Mapping):
            card_num = str(card.get("cardNumber") or card.get("name") or card.get("id") or "").lower().strip()
            def _to_hashable(val):
                if isinstance(val, (list, tuple)):
                    return tuple(_to_hashable(x) for x in val)
                if isinstance(val, Mapping):
                    return tuple(sorted((k, _to_hashable(v)) for k, v in val.items()))
                return val

            cache_key = (
                card_num,
                _to_hashable(card.get("pitch")),
                _to_hashable(card.get("power")),
                _to_hashable(card.get("defense")),
                _to_hashable(card.get("defenseValue")),
                _to_hashable(card.get("block")),
                _to_hashable(card.get("cost")),
                _to_hashable(card.get("has_go_again")),
                _to_hashable(card.get("go_again")),
                _to_hashable(card.get("dominate")),
                _to_hashable(card.get("has_dominate")),
                _to_hashable(card.get("overpower")),
                _to_hashable(card.get("has_overpower")),
                _to_hashable(card.get("piercing")),
                _to_hashable(card.get("phantasm")),
                _to_hashable(card.get("has_phantasm")),
                _to_hashable(card.get("on_hit_severity")),
                _to_hashable(card.get("has_on_hit")),
                _to_hashable(card.get("has_intimidate")),
                _to_hashable(card.get("intimidate")),
                _to_hashable(card.get("intimidate_count")),
            )
            if cache_key in _CARD_META_CACHE:
                res = dict(_CARD_META_CACHE[cache_key])
                res["raw"] = card
                return res
        elif hasattr(card, "to_dict"):
            card_dict = card.to_dict()
            card_num = str(card_dict.get("cardNumber") or card_dict.get("name") or card_dict.get("id") or "").lower().strip()
            cache_key = card_num
        else:
            card_num = ""
            cache_key = ""

        db = _get_cards_db()
        sem = _get_card_semantics()

        # Resolução de chave no DB e Semântica
        db_entry = db.get(card_num)
        sem_entry = sem.get(card_num)

        if db_entry is None or sem_entry is None:
            # Tentar slug sem pontuação
            slug = card_num.replace(" ", "_").replace("-", "_").replace("'", "").replace(",", "")
            while "__" in slug:
                slug = slug.replace("__", "_")
            if db_entry is None:
                db_entry = db.get(slug)
            if sem_entry is None:
                sem_entry = sem.get(slug)

        # 1. Pitch
        if isinstance(card, Mapping) and card.get("pitch") is not None and cls._safe_int(card.get("pitch", 0)) > 0:
            pitch = cls._safe_int(card["pitch"])
        elif db_entry and "pitch" in db_entry:
            pitch = cls._safe_int(db_entry["pitch"])
        elif "_blue" in card_num:
            pitch = 3
        elif "_yellow" in card_num:
            pitch = 2
        elif "_red" in card_num:
            pitch = 1
        else:
            pitch = 1

        # 2. Power
        power = cls._safe_int(card.get("power", 0)) if isinstance(card, Mapping) else 0
        if power == 0 and db_entry and "power" in db_entry:
            power = cls._safe_int(db_entry["power"])
        if power == 0 and not db_entry:
            # Fallback seguro somente se carta completamente ausente da base
            if any(k in card_num for k in ["zipper", "throttle", "zero_to_sixty", "fast_and_furious", "out_pace", "expedite", "snatch"]):
                power = 4 if pitch == 1 else (3 if pitch == 2 else 2)
            elif "pounder" in card_num or "trebuchet" in card_num:
                power = 5
            elif "harpoon" in card_num or "command_and_conquer" in card_num:
                power = 6 if pitch == 1 else 4

        # 3. Defense / Block
        defense = cls._safe_int(card.get("defenseValue") or card.get("defense") or card.get("block") or 0) if isinstance(card, Mapping) else 0
        if defense == 0 and db_entry and "defense" in db_entry:
            defense = cls._safe_int(db_entry["defense"])
        if defense == 0 and not db_entry:
            # Fallback seguro somente se carta completamente ausente da base
            if any(k in card_num for k in ["_red", "_yellow", "_blue"]) and not any(k in card_num for k in ["heart", "accelerator", "providence", "tunic"]):
                defense = 3 if pitch == 3 else 2

        # 4. Cost
        cost = cls._safe_int(card.get("cost", 0)) if (isinstance(card, Mapping) and "cost" in card) else 0
        if cost == 0 and db_entry and "cost" in db_entry:
            cost = cls._safe_int(db_entry["cost"])
        if cost == 0 and not db_entry:
            # Fallback seguro somente se carta completamente ausente da base
            if any(k in card_num for k in ["throttle", "pounder", "trebuchet", "staunch", "spinal", "pulverize", "buckling"]):
                cost = 2 if "spinal" not in card_num and "pulverize" not in card_num else 4
            elif any(k in card_num for k in ["zipper", "fast_and_furious", "out_pace", "expedite", "harpoon", "spark_of_genius", "command_and_conquer"]):
                cost = 1
            elif any(k in card_num for k in ["zero_to_sixty", "bios_update", "convection", "boom_grenade", "snatch", "leg_tap", "rising_knee"]):
                cost = 0

        # 5. Keywords e Propriedades de Combate
        sem_keywords = sem_entry.get("keywords", []) if sem_entry else []
        sem_evasion = sem_entry.get("evasion", {}) if sem_entry else {}

        # has_go_again
        has_go_again = False
        if isinstance(card, Mapping) and (card.get("has_go_again") or card.get("go_again")):
            has_go_again = True
        elif db_entry and db_entry.get("has_go_again"):
            has_go_again = True
        elif sem_entry and ("go_again" in sem_keywords or "boost" in sem_keywords):
            has_go_again = True
        elif not db_entry:
            has_go_again = any(k in card_num for k in [
                "zero_to_sixty", "throttle", "zipper", "expedite", "out_pace", "fast_and_furious", "leg_tap", "snatch", "rising_knee", "fai"
            ])

        # Se a carta possui requisitos condicionais (links dracônicos, combos ou cartas vermelhas),
        # não pode ser assumida com Go-Again incondicional no extrator estático
        if has_go_again and any(k in card_num for k in [
            "burning_blade_dance", "display_loyalty", "demonstrate_devotion", "cinderskin_devotion",
            "lava_vein_loyalty", "hot_on_their_heels", "mark_with_magma", "blaze_headlong"
        ]):
            has_go_again = False

        # dominate
        card_dom = bool(card.get("dominate") or card.get("has_dominate")) if isinstance(card, Mapping) else False
        sem_dom = bool(sem_evasion.get("dominate") or "dominate" in sem_keywords) if sem_entry else False
        dominate = card_dom or sem_dom or (not sem_entry and "dominate" in card_num)

        # overpower
        card_op = bool(card.get("overpower") or card.get("has_overpower")) if isinstance(card, Mapping) else False
        sem_op = bool(sem_evasion.get("overpower") or "overpower" in sem_keywords) if sem_entry else False
        overpower = card_op or sem_op or (not sem_entry and "overpower" in card_num)

        # piercing
        card_pierce = int(card.get("piercing", 0)) if isinstance(card, Mapping) else 0
        sem_pierce = int(sem_evasion.get("piercing", 0) or sem_entry.get("grants_piercing", 0) or (1 if "piercing" in sem_keywords else 0)) if sem_entry else 0
        piercing = card_pierce if card_pierce > 0 else (sem_pierce if sem_entry else (1 if "piercing" in card_num else 0))

        # phantasm
        card_phan = bool(card.get("phantasm") or card.get("has_phantasm")) if isinstance(card, Mapping) else False
        sem_phan = bool(sem_evasion.get("phantasm") or "phantasm" in sem_keywords) if sem_entry else False
        phantasm = card_phan or sem_phan or (not sem_entry and "phantasm" in card_num)

        # on_hit_severity
        card_sev = float(card.get("on_hit_severity", 0.0)) if isinstance(card, Mapping) else 0.0
        sem_sev = float(sem_entry.get("on_hit_severity", 0.0)) if sem_entry else 0.0
        if card_sev > 0:
            on_hit_severity = card_sev
        elif sem_entry:
            on_hit_severity = sem_sev
        else:
            on_hit_severity = 4.0 if any(oh in card_num for oh in DANGEROUS_ON_HITS) else 0.0

        # has_on_hit
        has_on_hit = False
        if isinstance(card, Mapping) and card.get("has_on_hit"):
            has_on_hit = True
        elif on_hit_severity > 0.0:
            has_on_hit = True
        elif sem_entry and (int(sem_entry.get("extra_on_hit_damage", 0)) > 0 or sem_entry.get("on_hit_disruption") is not None):
            has_on_hit = True
        elif any(oh in card_num for oh in DANGEROUS_ON_HITS):
            has_on_hit = True

        # Intimidate
        has_intimidate = False
        if isinstance(card, Mapping) and (card.get("has_intimidate") or card.get("intimidate")):
            has_intimidate = True
        elif sem_entry and "intimidate" in sem_keywords:
            has_intimidate = True
        elif any(k in card_num for k in ["pack_hunt", "alpha_rampage", "barraging_beatdown", "intimidate"]):
            has_intimidate = True

        intimidate_count = 0
        if has_intimidate:
            raw_i = card.get("intimidate_count", card.get("intimidate", 1)) if isinstance(card, Mapping) else 1
            intimidate_count = int(raw_i) if isinstance(raw_i, (int, float)) and not isinstance(raw_i, bool) else 1

        meta_dict = {
            "name": card_num,
            "pitch": pitch,
            "power": power,
            "defense": defense,
            "cost": cost,
            "has_go_again": has_go_again,
            "has_on_hit": has_on_hit,
            "has_intimidate": has_intimidate,
            "intimidate_count": intimidate_count,
            "dominate": dominate,
            "has_dominate": dominate,
            "overpower": overpower,
            "has_overpower": overpower,
            "piercing": piercing,
            "has_piercing": piercing > 0,
            "phantasm": phantasm,
            "has_phantasm": phantasm,
            "on_hit_severity": on_hit_severity,
        }

        if cache_key and len(_CARD_META_CACHE) < 32768:
            _CARD_META_CACHE[cache_key] = meta_dict

        res = dict(meta_dict)
        res["raw"] = card
        return res

    @staticmethod
    def _resolve_action_index(action: Mapping[str, Any]) -> Optional[int]:
        """Resolve o índice da carta com checagem explícita `is not None` (índice 0 é válido)."""
        if not isinstance(action, Mapping):
            return None
        for key in ("card_idx", "card_index", "slot_idx", "idx"):
            val = action.get(key)
            if val is not None:
                try:
                    return int(val)
                except (TypeError, ValueError):
                    continue
        return None

    @classmethod
    def _card_matches_name(cls, card: Any, target_lower: str) -> bool:
        """Compara nome/cardNumber normalizados em lowercase para fallback seguro."""
        if not target_lower:
            return False
        c_meta_name = str(cls.extract_card_meta(card).get("name", "")).lower().strip()
        if c_meta_name == target_lower:
            return True
        if isinstance(card, Mapping):
            for k in ("cardNumber", "name", "identifier"):
                if str(card.get(k, "")).lower().strip() == target_lower:
                    return True
        return str(card).lower().strip() == target_lower

    @classmethod
    def simulate_attack(cls, state, action: dict, resolve_combat_heuristically: bool = True):
        """
        Simula a execução de um ataque na fase principal (Phase M).
        Aplica desconto de pitch conforme CR 1.14.2, AP, buffs de equipamento,
        poder de combate vs bloqueio do oponente e vida.
        """
        if not isinstance(state, ImmutableGameState):
            state = ImmutableGameState(state)
            
        updates = {}
        act_type = str(action.get("type", "hand")).lower()
        act_name = str(action.get("cardNumber") or action.get("name") or "").lower().strip()

        if act_type in ("equipment_ability", "weapon_buff", "hero_ability"):
            buff_power = int(action.get("buff_power", 4 if "hammerhead" in act_name else (2 if "goliath" in act_name else 1)))
            updates["currentAttackBuff"] = int(state.get("currentAttackBuff", 0)) + buff_power
            ap = int(state.get("playerAP", state.get("actionPoints", 1)))
            has_go_again = bool(action.get("has_go_again", False))
            costs_ap = bool(
                action.get("costs_ap", False)
                or (act_type == "hero_ability" and not has_go_again)
                or (action.get("action_type") == "action" and not has_go_again)
            )
            new_ap = max(0, ap - 1) if costs_ap else ap
            updates["playerAP"] = new_ap
            updates["actionPoints"] = new_ap
            return state.without("_simulated_projected_damage").replace(**updates)

        hand = list(state.get("playerHand", []))
        pitch_zone = list(state.get("playerPitch", []))
        discard_zone = list(state.get("playerDiscard", []))

        played_card = None
        if act_type == "hand":
            target_idx = cls._resolve_action_index(action)
            if isinstance(target_idx, int) and 0 <= target_idx < len(hand):
                played_card = hand[target_idx]
                hand = [c for i, c in enumerate(hand) if i != target_idx]
            else:
                new_hand = []
                for c in hand:
                    if played_card is None and (
                        (action.get("raw") is not None and c is action.get("raw"))
                        or cls._card_matches_name(c, act_name)
                    ):
                        played_card = c
                    else:
                        new_hand.append(c)
                hand = new_hand
            updates["playerHand"] = tuple(hand)
            if played_card is None:
                played_card = action.get("raw") or action
        elif act_type == "arsenal":
            ars = list(state.get("playerArsenal") or state.get("playerArse") or [])
            target_idx = cls._resolve_action_index(action)
            if isinstance(target_idx, int) and 0 <= target_idx < len(ars):
                rem_ars = tuple(c for i, c in enumerate(ars) if i != target_idx)
            else:
                rem_ars = tuple(c for c in ars if (action.get("raw") is None or c is not action.get("raw")) and not cls._card_matches_name(c, act_name))
            updates["playerArsenal"] = rem_ars
            updates["playerArse"] = rem_ars
            played_card = action.get("raw") or action
        elif act_type == "banish":
            banish = state.get("playerBanish", [])
            updates["playerBanish"] = tuple([c for c in banish if not cls._card_matches_name(c, act_name)])
            played_card = action.get("raw") or action
        else:
            played_card = action.get("raw") or action

        card_meta = cls.extract_card_meta(played_card)
        cost = int(action.get("cost", card_meta.get("cost", 0)))

        resources = state.get("playerResources", [0, 0])
        floating = int(resources[0]) if resources and isinstance(resources, (list, tuple)) else 0

        if floating < cost:
            needed = cost - floating
            candidates = [(c, cls.extract_card_meta(c)) for c in hand]
            candidates.sort(key=lambda item: -item[1]["pitch"])
            rem_hand = []
            for c, meta in candidates:
                if needed > 0:
                    floating += meta["pitch"]
                    needed -= meta["pitch"]
                    pitch_zone.append(c)
                else:
                    rem_hand.append(c)
            hand = rem_hand
            updates["playerHand"] = tuple(hand)

        floating = max(0, floating - cost)
        updates["playerResources"] = (floating, 0)

        ap = int(state.get("playerAP", state.get("actionPoints", 1)))
        if action.get("has_go_again") is not None:
            has_go_again = bool(action["has_go_again"])
        else:
            try:
                from ai.policy.go_again_resolver import resolve_attack_go_again
                resolved_ga, _ = resolve_attack_go_again(act_name, state if isinstance(state, dict) else dict(state), hand_info=card_meta)
                has_go_again = resolved_ga
            except Exception:
                has_go_again = bool(card_meta.get("has_go_again", False))
        new_ap = ap if has_go_again else max(0, ap - 1)
        updates["playerAP"] = new_ap
        updates["actionPoints"] = new_ap

        if act_type == "hand":
            discard_zone.append(played_card)

        updates["playerPitch"] = tuple(pitch_zone)
        updates["playerDiscard"] = tuple(discard_zone)

        atk_buff = int(state.get("currentAttackBuff", 0))
        base_power = int(action.get("attackPower", action.get("power", card_meta.get("attackPower", card_meta.get("power", 4)))))
        atk_power = base_power + atk_buff

        updates["combatChainPower"] = atk_power
        active_chain = dict(state.get("activeChainLink", {}))
        if active_chain or state.get("activeChainLink") is not None:
            active_chain["totalPower"] = atk_power
            active_chain["power"] = atk_power
            active_chain["cardNumber"] = act_name
            updates["activeChainLink"] = ImmutableGameState(active_chain)

        is_dominate = bool(action.get("dominate", card_meta.get("dominate", False)))
        is_overpower = bool(action.get("overpower", card_meta.get("overpower", False)))
        has_phantasm = bool(action.get("phantasm", card_meta.get("phantasm", False)))
        has_on_hit = bool(action.get("has_on_hit", card_meta.get("has_on_hit", False)))
        piercing_val = int(action.get("piercing", card_meta.get("piercing", 0)))

        if not resolve_combat_heuristically:
            active_chain.update({
                "cardNumber": act_name,
                "totalPower": atk_power,
                "power": atk_power,
                "hasGoAgain": has_go_again,
                "dominate": is_dominate,
                "overpower": is_overpower,
                "phantasm": has_phantasm,
                "hasOnHit": has_on_hit,
                "piercing": piercing_val,
                "totalDefense": 0,
                "handCardsBlocked": 0,
            })
            updates["activeChainLink"] = ImmutableGameState(active_chain)
            updates["turnPhase"] = "B"
            return state.without("_simulated_projected_damage", "currentAttackBuff").replace(**updates)

        opp_hp = int(state.get("opponentHealth", state.get("opponentHP", state.get("theirHealth", state.get("theirHP", 40)))))
        opp_hand = list(state.get("opponentHand", []))

        raw_intim = action.get("intimidate")
        if raw_intim is None:
            raw_intim = action.get("intimidate_count", card_meta.get("intimidate_count", 0))
        if isinstance(raw_intim, bool):
            intimidate_count = 1 if raw_intim else 0
        elif isinstance(raw_intim, (int, float)):
            intimidate_count = max(0, int(raw_intim))
        elif action.get("has_intimidate") or card_meta.get("has_intimidate"):
            intimidate_count = int(action.get("intimidate_count", card_meta.get("intimidate_count", 1)))
        elif any(k in act_name.lower() for k in ["pack_hunt", "alpha_rampage", "barraging_beatdown", "intimidate"]):
            intimidate_count = int(action.get("intimidate_count", 1))
        else:
            intimidate_count = 0

        # CR 8.3.13: Phantasm Popping (destruído por carta 6+ poder)
        phantasm_popped = False
        has_opp_card_objs = bool(opp_hand and (isinstance(opp_hand[0], (dict, ImmutableGameState)) or hasattr(opp_hand[0], "get")))
        if has_phantasm and has_opp_card_objs:
            for c in opp_hand:
                if cls.extract_card_meta(c).get("power", 0) >= 6:
                    phantasm_popped = True
                    break

        base_hand_count = int(state.get("opponentHandCount", state.get("theirHandCount", len(opp_hand) if opp_hand else 3)))
        opp_hand_count = max(0, (len(opp_hand) if opp_hand else base_hand_count) - intimidate_count)

        if phantasm_popped:
            expected_block = atk_power
            cards_used_to_block = 1
        elif is_dominate:
            # CR 7.3.2a & CR 8.3.4: Defesa restrita a no máximo 1 carta da mão
            if has_opp_card_objs:
                usable_hand = opp_hand[intimidate_count:] if intimidate_count > 0 else opp_hand
                cards_def = [int(c.get("defense", c.get("block", 3))) for c in usable_hand]
                cards_def.sort(reverse=True)
                opp_hand_count = len(usable_hand)
                expected_block = min(atk_power, cards_def[0] if cards_def else 0)
                cards_used_to_block = 1 if (expected_block > 0 and opp_hand_count > 0) else 0
            else:
                base_hand_count = int(state.get("opponentHandCount", state.get("theirHandCount", 3)))
                opp_hand_count = max(0, base_hand_count - intimidate_count)
                expected_block = min(atk_power, 3 if opp_hand_count > 0 else 0)
                cards_used_to_block = 1 if opp_hand_count > 0 else 0
        elif is_overpower:
            # CR 7.3.2b & CR 8.3.22: Máximo de 1 carta de ação da mão para bloquear
            if has_opp_card_objs:
                usable_hand = opp_hand[intimidate_count:] if intimidate_count > 0 else opp_hand
                cards_def = [int(c.get("defense", c.get("block", 3))) for c in usable_hand]
                cards_def.sort(reverse=True)
                opp_hand_count = len(usable_hand)
                expected_block = min(atk_power, cards_def[0] if cards_def else 0)
                cards_used_to_block = 1 if (expected_block > 0 and opp_hand_count > 0) else 0
            else:
                base_hand_count = int(state.get("opponentHandCount", state.get("theirHandCount", 3)))
                opp_hand_count = max(0, base_hand_count - intimidate_count)
                expected_block = min(atk_power, 3 if opp_hand_count > 0 else 0)
                cards_used_to_block = min(opp_hand_count, 1)
        elif has_opp_card_objs:
            usable_hand = opp_hand[intimidate_count:] if intimidate_count > 0 else opp_hand
            cards_def = [int(c.get("defense", c.get("block", 3))) for c in usable_hand]
            cards_def.sort(reverse=True)
            opp_hand_count = len(usable_hand)

            if opp_hp <= 8:
                expected_block = min(atk_power, sum(cards_def))
                cards_used_to_block = min(opp_hand_count, (expected_block + 2) // 3)
            elif opp_hp <= 18:
                expected_block = min(atk_power, sum(cards_def[:max(1, len(cards_def) // 2)]))
                cards_used_to_block = min(opp_hand_count, (expected_block + 2) // 3)
            else:
                expected_block = min(atk_power, cards_def[0] if cards_def else 0)
                cards_used_to_block = 1 if expected_block > 0 else 0
        else:
            base_hand_count = int(state.get("opponentHandCount", state.get("theirHandCount", 3)))
            opp_hand_count = max(0, base_hand_count - intimidate_count)
            if opp_hp <= 8:
                expected_block = min(atk_power, int(opp_hand_count * 2.8))
                cards_used_to_block = min(opp_hand_count, (expected_block + 2) // 3)
            elif opp_hp <= 18:
                expected_block = min(atk_power, int(opp_hand_count * 1.8))
                cards_used_to_block = min(opp_hand_count, (expected_block + 2) // 3)
            else:
                expected_block = min(atk_power, int(opp_hand_count * 1.0))
                cards_used_to_block = min(opp_hand_count, (expected_block + 2) // 3)

        unblocked_damage = max(0, atk_power - expected_block)
        new_opp_hp = max(0, opp_hp - unblocked_damage)
        updates["opponentHealth"] = new_opp_hp
        updates["theirHealth"] = new_opp_hp
        updates["opponentHP"] = new_opp_hp
        updates["theirHP"] = new_opp_hp

        new_opp_hand = max(0, opp_hand_count - cards_used_to_block)
        
        has_on_hit = bool(action.get("has_on_hit", card_meta.get("has_on_hit", False)))
        if unblocked_damage > 0 and has_on_hit:
            new_opp_hand = max(0, new_opp_hand - 1)

        updates["opponentHandCount"] = new_opp_hand
        updates["theirHandCount"] = new_opp_hand

        return state.without("_simulated_projected_damage", "currentAttackBuff").replace(**updates)

    @classmethod
    def simulate_defense(cls, state, block_action: dict):
        """
        Simula a decisão de bloqueio na fase defensiva (Phase B).
        Soma a defesa total de multi-cartas contra o ataque recebido (CR 7.3 e 7.5),
        em vez de deduzir dano líquido por carta individualmente.
        """
        if not isinstance(state, ImmutableGameState):
            state = ImmutableGameState(state)
            
        updates = {}
        my_hp = int(state.get("playerHealth", state.get("playerHP", state.get("yourHealth", state.get("yourHP", 20)))))
        active_chain = dict(state.get("activeChainLink", {}))
        chain_cards = state.get("combatChain", [])
        first_chain_atk = chain_cards[0] if (chain_cards and isinstance(chain_cards, (list, tuple)) and isinstance(chain_cards[0], Mapping)) else {}
        incoming_power = int(
            active_chain.get("totalPower")
            or active_chain.get("power")
            or first_chain_atk.get("attackPower")
            or first_chain_atk.get("power")
            or state.get("combatChainPower", 4)
        )

        is_pass_block = (
            (isinstance(block_action, Mapping) and str(block_action.get("type", "")).lower() in ("pass", "pass_priority", "pass_block", "no_block"))
            or (
                isinstance(block_action, Mapping)
                and int(block_action.get("mode", 0) or 0) in (99, 100, 101, 31)
                and not block_action.get("cards")
                and not block_action.get("defense")
                and not block_action.get("block")
            )
        )
        if is_pass_block:
            cards_to_block = []
        elif isinstance(block_action, (list, tuple)):
            cards_to_block = list(block_action)
        elif isinstance(block_action, Mapping) and "cards" in block_action and isinstance(block_action["cards"], (list, tuple)):
            cards_to_block = list(block_action["cards"])
        elif isinstance(block_action, Mapping) and "blocking_cards" in block_action and isinstance(block_action["blocking_cards"], (list, tuple)):
            cards_to_block = list(block_action["blocking_cards"])
        elif isinstance(block_action, Mapping) and "card_names" in block_action and isinstance(block_action["card_names"], (list, tuple)):
            cards_to_block = list(block_action["card_names"])
        else:
            cards_to_block = [block_action]

        hand = list(state.get("playerHand", []))
        discard = list(state.get("playerDiscard", []))
        arsenal = list(state.get("playerArsenal") or state.get("playerArse") or [])
        equipment = [dict(e) if isinstance(e, Mapping) else e for e in state.get("playerEquipment", [])]
        arsenal_changed = False
        equip_changed = False
        hand_blocks_added = 0
        db = _get_cards_db()

        has_piercing = bool(active_chain.get("piercing") or active_chain.get("hasPiercing") or state.get("piercing"))
        used_equipment_block = False

        action_def = 0
        for c in cards_to_block:
            if isinstance(c, Mapping):
                c_meta = cls.extract_card_meta(c)
                val = int(c.get("defense", c.get("block", c_meta.get("defense", 0))))
                c_name = str(c.get("name") or c.get("cardNumber") or c_meta.get("name", "")).lower()
                c_sub = str(c.get("subtype", "")).lower()
                if any(slot in c_sub or slot in c_name for slot in ["head", "chest", "arms", "legs", "equipment", "shield"]):
                    used_equipment_block = True
            else:
                c_name = str(c).lower()
                c_meta = cls.extract_card_meta({"cardNumber": c_name})
                val = int(c_meta.get("defense", 0))
                if any(slot in c_name for slot in ["head", "chest", "arms", "legs", "equipment", "shield"]):
                    used_equipment_block = True

            action_def += val

            found_idx = -1
            raw_c_num = str(c.get("cardNumber", "")).lower() if isinstance(c, Mapping) else ""
            raw_c_name = str(c.get("name", "")).lower() if isinstance(c, Mapping) else ""
            for idx, h_card in enumerate(hand):
                h_meta = cls.extract_card_meta(h_card)
                h_name = str(h_meta.get("name", "")).lower()
                h_num = str(h_card.get("cardNumber", "")).lower() if isinstance(h_card, Mapping) else ""
                h_raw_name = str(h_card.get("name", "")).lower() if isinstance(h_card, Mapping) else ""
                if (
                    (c_name and (h_name == c_name or h_num == c_name or h_raw_name == c_name))
                    or (raw_c_num and h_num == raw_c_num)
                    or (raw_c_name and (h_name == raw_c_name or h_raw_name == raw_c_name))
                ):
                    found_idx = idx
                    break
            if found_idx >= 0:
                discard.append(hand.pop(found_idx))
                hand_blocks_added += 1
                continue

            # Ambush / bloqueio vindo do Arsenal
            ars_idx = -1
            for a_idx, a_card in enumerate(arsenal):
                a_meta = cls.extract_card_meta(a_card)
                a_name = str(a_meta.get("name", "")).lower()
                a_num = str(a_card.get("cardNumber", "")).lower() if isinstance(a_card, Mapping) else ""
                a_raw_name = str(a_card.get("name", "")).lower() if isinstance(a_card, Mapping) else ""
                if (
                    (c_name and (a_name == c_name or a_num == c_name or a_raw_name == c_name))
                    or (raw_c_num and a_num == raw_c_num)
                    or (raw_c_name and (a_name == raw_c_name or a_raw_name == raw_c_name))
                ):
                    ars_idx = a_idx
                    break
            if ars_idx >= 0:
                discard.append(arsenal.pop(ars_idx))
                arsenal_changed = True
                continue

            # Durabilidade de Equipamentos (Blade Break / Temper / Battleworn)
            for eq in equipment:
                if not isinstance(eq, dict):
                    continue
                eq_meta = cls.extract_card_meta(eq)
                eq_name = str(eq_meta.get("name", "")).lower()
                eq_num = str(eq.get("cardNumber", "")).lower()
                eq_raw_name = str(eq.get("name", "")).lower()
                if (
                    (c_name and (eq_name == c_name or eq_num == c_name or eq_raw_name == c_name))
                    or (raw_c_num and eq_num == raw_c_num)
                    or (raw_c_name and (eq_name == raw_c_name or eq_raw_name == raw_c_name))
                ):
                    used_equipment_block = True
                    db_entry = db.get(eq_name) or db.get(eq_num) or {}
                    eq_text = " ".join(
                        str(v) for v in (
                            eq.get("keywords", ""), eq.get("text", ""), eq.get("abilities", ""),
                            db_entry.get("text", ""), db_entry.get("keywords", ""),
                        ) if v
                    ).lower()
                    if eq.get("blade_break") or "blade break" in eq_text or "blade_break" in eq_text:
                        eq["isBroken"] = True
                        equip_changed = True
                    elif eq.get("temper") or "temper" in eq_text:
                        cur_def = int(eq.get("defense", eq.get("block", eq_meta.get("defense", 0))) or 0)
                        new_def = max(0, cur_def - 1)
                        eq["defense"] = new_def
                        if "block" in eq:
                            eq["block"] = new_def
                        if new_def <= 0:
                            eq["isBroken"] = True
                        equip_changed = True
                    elif eq.get("battleworn") or "battleworn" in eq_text:
                        cur_def = int(eq.get("defense", eq.get("block", eq_meta.get("defense", 0))) or 0)
                        new_def = max(0, cur_def - 1)
                        eq["defense"] = new_def
                        if "block" in eq:
                            eq["block"] = new_def
                        equip_changed = True
                    break

        updates["playerHand"] = tuple(hand)
        updates["playerDiscard"] = tuple(discard)
        if arsenal_changed:
            updates["playerArsenal"] = tuple(arsenal)
            updates["playerArse"] = tuple(arsenal)
        if equip_changed:
            updates["playerEquipment"] = tuple(ImmutableGameState(e) if isinstance(e, dict) else e for e in equipment)

        prev_def = int(active_chain.get("totalDefense", 0))
        prev_hand_blocks = int(active_chain.get("handCardsBlocked", 0) or 0)
        
        projected_damage = int(state.get("_simulated_projected_damage", 0))
        base_hp = my_hp + projected_damage

        total_def = prev_def + action_def
        active_chain["totalDefense"] = total_def
        active_chain["defense"] = total_def
        active_chain["block"] = total_def
        active_chain["handCardsBlocked"] = prev_hand_blocks + hand_blocks_added
        updates["activeChainLink"] = ImmutableGameState(active_chain)

        eff_incoming = incoming_power + (1 if (has_piercing and used_equipment_block) else 0)
        taken_damage = max(0, eff_incoming - total_def)
        new_hp = max(0, base_hp - taken_damage)
        updates["playerHealth"] = new_hp
        updates["playerHP"] = new_hp
        updates["yourHealth"] = new_hp
        updates["yourHP"] = new_hp
        updates["_simulated_projected_damage"] = taken_damage

        return state.replace(**updates)

    @classmethod
    def simulate_pitch(cls, state, pitch_action: dict):
        """
        Simula a geração de recursos na fase de Pitch (Phase P / PDECK).
        """
        if not isinstance(state, ImmutableGameState):
            state = ImmutableGameState(state)
            
        updates = {}
        resources = state.get("playerResources", [0, 0])
        floating = int(resources[0]) if resources and isinstance(resources, (list, tuple)) else 0
        required_cost = int(resources[1]) if resources and isinstance(resources, (list, tuple)) and len(resources) > 1 else 0
        
        card_name = cls.extract_card_meta(pitch_action)["name"]
        if "pitch" in pitch_action:
            pitch_val = cls._safe_int(pitch_action["pitch"], 0)
        else:
            meta = cls.extract_card_meta(pitch_action)
            pitch_val = meta["pitch"]

        hand = list(state.get("playerHand", []))
        pitch_zone = list(state.get("playerPitch", []))
        new_hand = []
        found = False

        target_idx = cls._resolve_action_index(pitch_action)
        card_name_low = str(card_name or "").lower().strip()
        if isinstance(target_idx, int) and 0 <= target_idx < len(hand):
            found = True
            found_card = hand[target_idx]
            new_hand = [c for i, c in enumerate(hand) if i != target_idx]
            pitch_zone.append(found_card)
        else:
            for c in hand:
                if not found and (
                    (pitch_action.get("raw") is not None and c is pitch_action.get("raw"))
                    or cls._card_matches_name(c, card_name_low)
                ):
                    found = True
                    pitch_zone.append(c)
                else:
                    new_hand.append(c)

        updates["playerHand"] = tuple(new_hand)
        updates["playerPitch"] = tuple(pitch_zone)
        if found:
            surplus = max(0, pitch_val - required_cost)
            rem_req = max(0, required_cost - pitch_val)
            updates["playerResources"] = (floating + surplus, rem_req)
            if required_cost > 0 and rem_req == 0:
                current_ap = int(state.get("playerAP", state.get("actionPoints", 1)))
                updates["playerAP"] = max(0, current_ap - 1)
                updates["actionPoints"] = max(0, current_ap - 1)

        return state.replace(**updates)

    @classmethod
    def simulate_step(cls, state, action: dict, with_vector: bool = True, resolve_combat_heuristically: bool = True):
        """
        Ponto de entrada unificado para simulação de passo.
        """
        if not isinstance(state, ImmutableGameState):
            state = ImmutableGameState(state)
            
        act_type = str(action.get("type", "")).lower()
        phase = str(state.get("turnPhase", state.get("phase", "M"))).upper()

        if phase in ("B", "DEFENSE") and (
            act_type in ("pass", "no_block", "pass_priority", "pass_block")
            or "block" in act_type
            or int(action.get("mode", 0) or 0) in (99, 100, 101, 31)
        ):
            next_state = cls.simulate_defense(state, action)
        elif act_type in ("pass", "end_turn", "close_chain", "pass_priority", "pass_block"):
            next_state = state
        elif "block" in act_type:
            next_state = cls.simulate_defense(state, action)
        elif "pitch" in act_type or phase in ("P", "PDECK"):
            next_state = cls.simulate_pitch(state, action)
        else:
            next_state = cls.simulate_attack(state, action, resolve_combat_heuristically=resolve_combat_heuristically)

        vec = FaBPolicyValueNetwork.extract_state_vector(next_state) if with_vector else None
        return next_state, vec

    @classmethod
    def get_fast_legal_actions(cls, state: Any) -> List[Dict[str, Any]]:
        """
        Enumera de forma ultra-rápida as ações legais para Fase M e Fase B.
        """
        raw_tp = state.get("turnPhase", state.get("phase", "M"))
        if isinstance(raw_tp, Mapping):
            raw_tp = raw_tp.get("turnPhase", "M")
        phase = str(raw_tp or "M").upper()

        hand = list(state.get("playerHand") or ())
        equip = list(state.get("playerEquipment") or ())
        weapons = list(state.get("playerWeapons") or ())

        if phase in ("B", "BLOCK", "DEFENSE"):
            actions: List[Dict[str, Any]] = [
                {"type": "pass_block", "name": "pass_block", "mode": 99}
            ]
            active_chain = state.get("activeChainLink") or {}
            is_dominate = bool(
                (isinstance(active_chain, Mapping) and active_chain.get("dominate"))
                or state.get("dominate")
            )
            already_blocked_from_hand = bool(
                isinstance(active_chain, Mapping) and int(active_chain.get("handCardsBlocked", 0) or 0) > 0
            )
            if not (is_dominate and already_blocked_from_hand):
                db = _get_cards_db()
                for idx, c in enumerate(hand):
                    meta = cls.extract_card_meta(c)
                    c_name = meta.get("name") or f"block_{idx}"
                    c_type = str(c.get("type", c.get("cardType", "")) if isinstance(c, Mapping) else "").upper()
                    if not c_type:
                        c_type = str((db.get(c_name) or {}).get("type", "")).upper()
                    # CR 7.3.2: Defense Reactions não podem ser declaradas como bloqueio na Phase B
                    if c_type in ("DR", "DEFENSE REACTION"):
                        continue
                    def_val = int(c.get("defense", c.get("block", meta.get("defense", 0))) or 0) if isinstance(c, Mapping) else int(meta.get("defense", 0) or 0)
                    if def_val > 0:
                        actions.append({
                            "type": "block",
                            "name": c_name,
                            "cardNumber": c_name,
                            "defense": def_val,
                            "block": def_val,
                            "pitch": meta.get("pitch", 1),
                            "mode": 27,
                            "slot_idx": idx,
                            "cards": [c],
                            "raw": c,
                        })
            for eq_idx, eq in enumerate(equip):
                eq_meta = cls.extract_card_meta(eq)
                def_val = int(eq.get("defense", eq.get("block", eq_meta.get("defense", 0))) or 0) if isinstance(eq, Mapping) else int(eq_meta.get("defense", 0) or 0)
                is_broken = bool(isinstance(eq, Mapping) and (eq.get("broken") or eq.get("isBroken") or eq.get("exhausted")))
                if def_val > 0 and not is_broken:
                    eq_name = eq_meta.get("name") or f"equip_block_{eq_idx}"
                    actions.append({
                        "type": "block",
                        "name": eq_name,
                        "cardNumber": eq_name,
                        "defense": def_val,
                        "block": def_val,
                        "is_equipment": True,
                        "mode": 3,
                        "slot_idx": eq_idx,
                        "cards": [eq],
                        "raw": eq,
                    })
            return actions

        # Fase M (Main Phase)
        actions = []
        ap = int(state.get("playerAP", state.get("actionPoints", 1)) or 0)
        resources = state.get("playerResources", (0, 0))
        floating = int(resources[0]) if isinstance(resources, (list, tuple)) and resources else (int(resources) if isinstance(resources, (int, float)) else 0)
        hand_metas = [cls.extract_card_meta(c) for c in hand]
        total_pitch = sum(int(m.get("pitch", 0) or 0) for m in hand_metas)

        if ap > 0:
            weapon_sources = list(weapons)
            if not weapon_sources:
                for eq in equip:
                    if isinstance(eq, Mapping) and "weapon" in str(eq.get("slot", eq.get("type", ""))).lower():
                        weapon_sources.append(eq)
            for w_idx, wep in enumerate(weapon_sources):
                w_meta = cls.extract_card_meta(wep)
                w_cost = int(wep.get("cost", w_meta.get("cost", 1)) or 0) if isinstance(wep, Mapping) else int(w_meta.get("cost", 1) or 0)
                w_power = int(wep.get("power", w_meta.get("power", 3)) or 0) if isinstance(wep, Mapping) else int(w_meta.get("power", 3) or 0)
                is_exhausted = bool(isinstance(wep, Mapping) and (wep.get("exhausted") or wep.get("used")))
                if not is_exhausted and w_power > 0 and (floating + total_pitch >= w_cost):
                    w_name = w_meta.get("name") or f"weapon_{w_idx}"
                    actions.append({
                        "type": "weapon",
                        "name": w_name,
                        "cardNumber": w_name,
                        "power": w_power,
                        "cost": w_cost,
                        "has_go_again": bool(wep.get("has_go_again", w_meta.get("has_go_again", False))) if isinstance(wep, Mapping) else bool(w_meta.get("has_go_again", False)),
                        "mode": 16,
                        "slot_idx": w_idx,
                        "raw": wep,
                    })

            for idx, (c, meta) in enumerate(zip(hand, hand_metas)):
                c_cost = int(c.get("cost", meta.get("cost", 0)) or 0) if isinstance(c, Mapping) else int(meta.get("cost", 0) or 0)
                c_pitch = int(meta.get("pitch", 0) or 0)
                avail_for_card = floating + (total_pitch - c_pitch)
                if avail_for_card >= c_cost:
                    c_name = meta.get("name") or f"hand_{idx}"
                    actions.append({
                        "type": "hand",
                        "name": c_name,
                        "cardNumber": c_name,
                        "power": int(c.get("power", meta.get("power", 0)) or 0) if isinstance(c, Mapping) else int(meta.get("power", 0) or 0),
                        "cost": c_cost,
                        "pitch": c_pitch,
                        "defense": int(c.get("defense", meta.get("defense", 0)) or 0) if isinstance(c, Mapping) else int(meta.get("defense", 0) or 0),
                        "has_go_again": bool(c.get("has_go_again", meta.get("has_go_again", False))) if isinstance(c, Mapping) else bool(meta.get("has_go_again", False)),
                        "dominate": bool(meta.get("dominate", False)),
                        "overpower": bool(meta.get("overpower", False)),
                        "phantasm": bool(meta.get("phantasm", False)),
                        "has_on_hit": bool(meta.get("has_on_hit", False)),
                        "piercing": int(meta.get("piercing", 0) or 0),
                        "mode": 27,
                        "slot_idx": idx,
                        "raw": c,
                    })

        actions.append({"type": "pass_priority", "name": "pass_priority", "mode": 99})
        return actions
