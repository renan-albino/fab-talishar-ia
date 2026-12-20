"""
ai/training/headless_env.py
===========================
Headless, in-memory self-play loop for training the FaB AI.
Runs MCTS vs MCTS locally using GameSimulator and real canonical decks from decks/*.json,
bypassing Talishar API and Docker dependencies for maximum throughput.
"""

import os
import json
import random
import numpy as np
from collections.abc import Mapping
from typing import List, Dict, Any, Tuple, Optional
import torch

from ai.mcts.standard_mcts import MCTSEngine
from ai.mcts.ismcts import ISMCTSEngine, calculate_adaptive_mcts_budget
from ai.game_simulator import GameSimulator
from ai.model import FaBPolicyValueNetwork
from config.settings import SETTINGS, DATA_DIR, PROJECT_ROOT
from ai.mcts.state import ImmutableGameState
from ai.env import build_decision


_FAB_CARDS_DB: Optional[dict] = None
_DECKS_CACHE: Dict[str, dict] = {}
_PARSED_DECKS_CACHE: Dict[str, Tuple[dict, List[dict], List[dict], List[dict]]] = {}


class _TrajectoryStep(tuple):
    """Tupla (vec, policy, player_id, board_eval) compatível com desempacotamento de 3 itens."""
    def __new__(cls, items, decision=None, policy_k=None):
        obj = super().__new__(cls, items)
        obj.decision = decision
        obj.policy_k = policy_k
        return obj

    def __iter__(self):
        return iter(self[:3])


def _get_cards_db() -> dict:
    global _FAB_CARDS_DB
    if _FAB_CARDS_DB is None:
        db_path = DATA_DIR / "fab_cards_db.json"
        if db_path.exists():
            with open(db_path, "r", encoding="utf-8") as f:
                _FAB_CARDS_DB = json.load(f)
        else:
            _FAB_CARDS_DB = {}
    return _FAB_CARDS_DB


def _get_deck_data(deck_name: str) -> dict:
    global _DECKS_CACHE
    safe_name = os.path.splitext(os.path.basename(str(deck_name or "")))[0].lower()
    if safe_name and safe_name in _DECKS_CACHE:
        return _DECKS_CACHE[safe_name]

    decks_dir = os.path.join(str(PROJECT_ROOT), "decks")
    deck_path = os.path.join(decks_dir, f"{safe_name}.json") if safe_name else ""
    if not deck_path or not os.path.exists(deck_path):
        # Fallback para primeiro deck disponível
        available = sorted(f for f in os.listdir(decks_dir) if f.endswith(".json")) if os.path.isdir(decks_dir) else []
        if available:
            deck_path = os.path.join(decks_dir, available[0])
            safe_name = os.path.splitext(available[0])[0].lower()

    if deck_path and os.path.exists(deck_path):
        try:
            with open(deck_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                _DECKS_CACHE[safe_name] = data
                return data
        except Exception:
            pass
    return {"name": str(deck_name or "fallback"), "cards": []}


class HeadlessSelfPlayLoop:
    """
    Simula uma partida completa de Flesh and Blood em memória,
    utilizando baralhos reais de decks/*.json, dados de fab_cards_db.json
    e o GameSimulator determinístico para alta velocidade de self-play.
    """
    def __init__(
        self,
        model: FaBPolicyValueNetwork,
        opp_model: Optional[FaBPolicyValueNetwork] = None,
        mcts_sims: int = None,
        device: str = None,
        training_mode: bool = False,
        use_ismcts: bool = False,
    ):
        self.model = model
        self.opp_model = opp_model or model
        self.device = device or SETTINGS.device
        self.mcts_sims = mcts_sims or SETTINGS.mcts_simulations
        self.training_mode = bool(training_mode)
        self.use_ismcts = bool(use_ismcts)
        self.cards_db = _get_cards_db()

    def _card_type(self, card: Any, meta: Optional[dict] = None) -> str:
        cid_key = str(
            (card.get("cardNumber") if isinstance(card, Mapping) else None)
            or (meta.get("cardNumber") if isinstance(meta, Mapping) else None)
            or (meta.get("name") if isinstance(meta, Mapping) else None)
            or ""
        ).lower().strip()
        return str(
            (card.get("type") if isinstance(card, Mapping) else None)
            or (meta.get("type") if isinstance(meta, Mapping) else None)
            or self.cards_db.get(cid_key, {}).get("type", "")
        ).upper().strip()

    @staticmethod
    def _reset_weapons(weapons: Any) -> tuple:
        out = []
        for w in weapons or ():
            if isinstance(w, Mapping):
                d = dict(w)
                d["used"] = False
                out.append(ImmutableGameState(d))
            else:
                out.append(w)
        return tuple(out)

    @staticmethod
    def _pay_reaction_cost(state: ImmutableGameState, cost: int, skip_hand_idx: int = -1) -> Tuple[List[Any], List[Any], int]:
        res = state.get("playerResources", (0, 0))
        floating = int(res[0]) if isinstance(res, (list, tuple)) and res else 0
        hand = list(state.get("playerHand", ()))
        pitch_zone = list(state.get("playerPitch", ()))
        if floating < cost:
            needed = cost - floating
            indexed = [
                (i, c, int(c["pitch"]) if isinstance(c, Mapping) and "pitch" in c else int(GameSimulator.extract_card_meta(c).get("pitch", 0)))
                for i, c in enumerate(hand)
                if i != skip_hand_idx
            ]
            indexed.sort(key=lambda item: -item[2])
            pitched_idxs = set()
            for i, c, p_val in indexed:
                if needed > 0 and p_val > 0:
                    floating += p_val
                    needed -= p_val
                    pitch_zone.append(c)
                    pitched_idxs.add(i)
            hand = [c for i, c in enumerate(hand) if i not in pitched_idxs]
        floating = max(0, floating - cost)
        return hand, pitch_zone, floating

    def _parse_deck(self, deck_name: str) -> Tuple[dict, List[dict], List[dict], List[dict]]:
        """
        Carrega o baralho e separa em:
        (hero_meta, equipment_cards, weapon_cards, main_deck_cards)
        """
        safe_name = os.path.splitext(os.path.basename(deck_name))[0].lower()
        if safe_name in _PARSED_DECKS_CACHE:
            hero_meta, equipment, weapons, main_deck = _PARSED_DECKS_CACHE[safe_name]
            return dict(hero_meta), [dict(c) for c in equipment], [dict(c) for c in weapons], [dict(c) for c in main_deck]

        raw_deck = _get_deck_data(deck_name)
        hero_meta = None
        equipment = []
        weapons = []
        main_deck = []

        cards = raw_deck.get("cards", [])
        for entry in cards:
            cid = str(entry.get("identifier", "")).lower().strip()
            total = int(entry.get("total", 1))
            meta = dict(self.cards_db.get(cid, {}))
            if not meta:
                meta = {"id": cid, "name": cid.replace("_", " ").title(), "cost": 0, "power": 3, "defense": 2, "pitch": 1}
            else:
                meta = dict(meta)

            meta["cardNumber"] = cid
            meta["name"] = meta.get("name") or cid.replace("_", " ").title()

            # Enriquece com campos canônicos (pitch, cost, power, defense, has_go_again)
            sim_meta = GameSimulator.extract_card_meta(meta)
            for k in ("pitch", "cost", "power", "defense", "has_go_again", "has_on_hit", "dominate", "overpower"):
                if k in sim_meta and k not in meta:
                    meta[k] = sim_meta[k]

            slot = str(meta.get("slot", ""))
            ctype = str(meta.get("type", ""))

            if slot == "Hero" or ctype == "C":
                hero_meta = meta
            elif ctype == "W" or slot in ("Weapon", "Weapons"):
                weapons.append(meta)
            elif ctype == "E" or slot in ("Head", "Chest", "Arms", "Legs", "Off-Hand", "Quiver"):
                equipment.append(meta)
            else:
                for _ in range(total):
                    main_deck.append(dict(meta))

        # Fallback de herói se não detectado
        if hero_meta is None:
            hero_meta = {
                "id": raw_deck.get("name", "hero").lower(),
                "name": raw_deck.get("name", "Hero"),
                "is_young": False
            }

        # Fallback para main deck vazio
        if not main_deck:
            main_deck = [{
                "cardNumber": f"generic_attack_{i}",
                "name": f"Generic Strike {i}",
                "pitch": (i % 3) + 1,
                "cost": i % 3,
                "power": 4,
                "defense": 3
            } for i in range(40)]

        parsed_tuple = (hero_meta, equipment, weapons, main_deck)
        _PARSED_DECKS_CACHE[safe_name] = parsed_tuple
        return dict(hero_meta), [dict(c) for c in equipment], [dict(c) for c in weapons], [dict(c) for c in main_deck]

    def _init_state(self, deck1: str, deck2: str, seed: Optional[int] = None) -> ImmutableGameState:
        """Inicializa o estado com cartas, equipamentos e bibliotecas reais."""
        p1_hero, p1_eq, p1_wep, p1_deck = self._parse_deck(deck1)
        p2_hero, p2_eq, p2_wep, p2_deck = self._parse_deck(deck2)

        rng = random.Random(seed if seed is not None else random.getrandbits(32))
        p1_deck_shuffled = list(p1_deck)
        p2_deck_shuffled = list(p2_deck)
        rng.shuffle(p1_deck_shuffled)
        rng.shuffle(p2_deck_shuffled)

        # Mão inicial de 4 cartas
        p1_hand = tuple(p1_deck_shuffled[:4])
        p1_draw_pile = tuple(p1_deck_shuffled[4:])

        p2_hand = tuple(p2_deck_shuffled[:4])
        p2_draw_pile = tuple(p2_deck_shuffled[4:])

        p1_is_young = "young" in str(p1_hero.get("subtype", "")).lower() or p1_hero.get("is_young", False)
        p2_is_young = "young" in str(p2_hero.get("subtype", "")).lower() or p2_hero.get("is_young", False)

        p1_hp = 20 if p1_is_young else 40
        p2_hp = 20 if p2_is_young else 40

        # Equipamentos ativos
        p1_equipment = tuple(p1_eq[:4])
        p2_equipment = tuple(p2_eq[:4])

        return ImmutableGameState({
            "playerHealth": p1_hp,
            "yourHealth": p1_hp,
            "opponentHealth": p2_hp,
            "theirHealth": p2_hp,
            "playerHand": p1_hand,
            "opponentHand": p2_hand,
            "playerDeck": p1_draw_pile,
            "opponentDeck": p2_draw_pile,
            "playerEquipment": p1_equipment,
            "opponentEquipment": p2_equipment,
            "playerWeapons": tuple(p1_wep),
            "opponentWeapons": tuple(p2_wep),
            "playerPitch": tuple(),
            "opponentPitch": tuple(),
            "playerDiscard": tuple(),
            "opponentDiscard": tuple(),
            "playerArsenal": tuple(),
            "opponentArsenal": tuple(),
            "turnPhase": "M",
            "phase": "M",
            "playerAP": 1,
            "actionPoints": 1,
            "playerResources": (0, 0),
            "opponentHandCount": len(p2_hand),
            "theirHandCount": len(p2_hand),
            "combatChainPower": 0,
            "activeChainLink": ImmutableGameState({}),
            "combatChain": tuple(),
            "currentChainLink": 0,
            "playerHero": p1_hero.get("id", "hero1"),
            "opponentHero": p2_hero.get("id", "hero2"),
        })

    def _get_legal_actions(self, state: ImmutableGameState) -> List[Dict[str, Any]]:
        """Gera ações legais respeitando a fase atual (M, B, A, D, ARS)."""
        actions = []
        phase = str(state.get("turnPhase", state.get("phase", "M"))).upper()

        if phase in ("M", "MAIN"):
            ap = int(state.get("playerAP", 1))
            res = state.get("playerResources", (0, 0))
            floating = int(res[0]) if isinstance(res, (list, tuple)) else 0
            hand = list(state.get("playerHand", []))

            # Pitch disponível na mão
            available_pitch = sum(
                int(c["pitch"]) if isinstance(c, Mapping) and "pitch" in c else GameSimulator.extract_card_meta(c)["pitch"]
                for c in hand
            )
            total_purchasing_power = floating + available_pitch

            if ap > 0:
                # 1. Atacar com armas equipadas (uma vez por turno)
                for wep_idx, wep in enumerate(state.get("playerWeapons", [])):
                    if isinstance(wep, Mapping) and wep.get("used"):
                        continue
                    w_meta = wep if (isinstance(wep, Mapping) and "cost" in wep and "power" in wep and "name" in wep) else GameSimulator.extract_card_meta(wep)
                    cost = int(w_meta.get("cost", 0))
                    if total_purchasing_power >= cost:
                        actions.append({
                            "type": "weapon",
                            "name": w_meta["name"],
                            "cardNumber": w_meta.get("name"),
                            "slot_idx": wep_idx,
                            "mode": 17,
                            "cost": cost,
                            "power": int(w_meta.get("power", 2)),
                            "has_go_again": bool(w_meta.get("has_go_again", False))
                        })

                # 2. Jogar cartas da mão
                for idx, card in enumerate(hand):
                    meta = card if (isinstance(card, Mapping) and "cost" in card and "pitch" in card and "power" in card and "name" in card) else GameSimulator.extract_card_meta(card)
                    if self._card_type(card, meta) in ("DR", "DEFENSE REACTION", "AR", "ATTACK REACTION"):
                        continue
                    cost = int(meta.get("cost", 0))
                    # A carta gasta a si mesma se for jogada, então os outros cards fornecem pitch
                    pitch_others = total_purchasing_power - int(meta["pitch"])
                    if pitch_others >= cost or floating >= cost:
                        actions.append({
                            "type": "hand",
                            "name": meta["name"],
                            "cardNumber": meta.get("cardNumber") or meta.get("name"),
                            "card_idx": idx,
                            "card_index": idx,
                            "slot_idx": idx,
                            "mode": min(idx, 7),
                            "cost": cost,
                            "power": int(meta.get("power", 3)),
                            "has_go_again": bool(meta.get("has_go_again", False)),
                            "dominate": bool(meta.get("dominate", False)),
                            "overpower": bool(meta.get("overpower", False)),
                            "raw": card
                        })

                # 3. Jogar ataques do Arsenal
                for ars_idx, card in enumerate(state.get("playerArsenal", [])):
                    meta = card if (isinstance(card, Mapping) and "cost" in card and "power" in card and "name" in card) else GameSimulator.extract_card_meta(card)
                    if self._card_type(card, meta) in ("DR", "DEFENSE REACTION", "AR", "ATTACK REACTION"):
                        continue
                    cost = int(meta.get("cost", 0))
                    if total_purchasing_power >= cost:
                        actions.append({
                            "type": "arsenal",
                            "name": meta["name"],
                            "cardNumber": meta.get("cardNumber") or meta.get("name"),
                            "card_idx": ars_idx,
                            "slot_idx": ars_idx,
                            "is_arsenal": True,
                            "mode": 5,
                            "cost": cost,
                            "power": int(meta.get("power", 3)),
                            "has_go_again": bool(meta.get("has_go_again", False)),
                            "dominate": bool(meta.get("dominate", False)),
                            "overpower": bool(meta.get("overpower", False)),
                            "raw": card,
                        })

            # Sempre pode passar prioridade
            actions.append({"type": "pass_priority", "mode": 31})

        elif phase in ("B", "DEFENSE"):
            # Fase defensiva: pode passar (não bloquear) ou bloquear com equipamentos e cartas da mão (CR 7.3.2)
            actions.append({"type": "pass_priority", "mode": 31})
            active_chain = state.get("activeChainLink", {})
            is_dominate = bool(active_chain.get("dominate") or active_chain.get("hasDominate")) if hasattr(active_chain, "get") else False
            is_overpower = bool(active_chain.get("overpower") or active_chain.get("hasOverpower")) if hasattr(active_chain, "get") else False
            already_blocked_hand = int(active_chain.get("handCardsBlocked", 0) or 0) if hasattr(active_chain, "get") else 0
            already_blocked_actions = int(active_chain.get("actionCardsBlocked", 0) or 0) if hasattr(active_chain, "get") else 0
            blocked_eq_slots = set(active_chain.get("blockedEquipSlots", ())) if hasattr(active_chain, "get") else set()

            for eq_idx, eq in enumerate(state.get("playerEquipment", [])):
                if eq_idx in blocked_eq_slots:
                    continue
                if isinstance(eq, Mapping) and (eq.get("isBroken") or eq.get("broken")):
                    continue
                eq_meta = eq if (isinstance(eq, Mapping) and "defense" in eq and "name" in eq) else GameSimulator.extract_card_meta(eq)
                def_val = int(eq_meta.get("defense", 0))
                if def_val > 0:
                    actions.append({
                        "type": "block",
                        "name": eq_meta["name"],
                        "cardNumber": eq_meta.get("name"),
                        "is_equipment": True,
                        "slot_idx": eq_idx,
                        "mode": 3,
                        "defense": def_val,
                        "cards": [eq]
                    })

            if not (is_dominate and already_blocked_hand >= 1):
                hand = list(state.get("playerHand", []))
                for idx, card in enumerate(hand):
                    meta = card if (isinstance(card, Mapping) and "defense" in card and "name" in card) else GameSimulator.extract_card_meta(card)
                    c_type = self._card_type(card, meta)
                    if c_type in ("DR", "DEFENSE REACTION"):
                        continue
                    is_action_card = c_type in ("AA", "A", "ATTACK ACTION", "ACTION") or "ACTION" in c_type
                    if is_overpower and already_blocked_actions >= 1 and is_action_card:
                        continue
                    def_val = int(meta.get("defense", 0))
                    if def_val > 0:
                        actions.append({
                            "type": "block",
                            "name": meta["name"],
                            "cardNumber": meta.get("name"),
                            "slot_idx": idx,
                            "mode": 28,
                            "defense": def_val,
                            "is_action_card": is_action_card,
                            "cards": [card][:1] if is_dominate else [card]
                        })

        elif phase in ("A", "AR", "ATTACK_REACTION"):
            actions.append({"type": "pass_priority", "mode": 31})
            res = state.get("playerResources", (0, 0))
            floating = int(res[0]) if isinstance(res, (list, tuple)) else 0
            hand = list(state.get("playerHand", []))
            available_pitch = sum(
                int(c["pitch"]) if isinstance(c, Mapping) and "pitch" in c else GameSimulator.extract_card_meta(c)["pitch"]
                for c in hand
            )
            total_power_res = floating + available_pitch
            for idx, card in enumerate(hand):
                meta = GameSimulator.extract_card_meta(card)
                if self._card_type(card, meta) not in ("AR", "ATTACK REACTION"):
                    continue
                cost = int(meta.get("cost", 0))
                if total_power_res - int(meta.get("pitch", 0)) >= cost or floating >= cost:
                    actions.append({
                        "type": "attack_reaction",
                        "name": meta["name"],
                        "cardNumber": meta.get("name"),
                        "card_index": idx,
                        "slot_idx": idx,
                        "is_arsenal": False,
                        "mode": 27,
                        "cost": cost,
                        "power": int(meta.get("power", 3) or 3),
                        "raw": card,
                    })
            for ars_idx, card in enumerate(state.get("playerArsenal", [])):
                meta = GameSimulator.extract_card_meta(card)
                if self._card_type(card, meta) not in ("AR", "ATTACK REACTION"):
                    continue
                cost = int(meta.get("cost", 0))
                if total_power_res >= cost:
                    actions.append({
                        "type": "attack_reaction",
                        "name": meta["name"],
                        "cardNumber": meta.get("name"),
                        "card_index": ars_idx,
                        "slot_idx": ars_idx,
                        "is_arsenal": True,
                        "mode": 27,
                        "cost": cost,
                        "power": int(meta.get("power", 3) or 3),
                        "raw": card,
                    })

        elif phase in ("D", "DR", "DEFENSE_REACTION"):
            actions.append({"type": "pass_priority", "mode": 31})
            res = state.get("playerResources", (0, 0))
            floating = int(res[0]) if isinstance(res, (list, tuple)) else 0
            hand = list(state.get("playerHand", []))
            available_pitch = sum(
                int(c["pitch"]) if isinstance(c, Mapping) and "pitch" in c else GameSimulator.extract_card_meta(c)["pitch"]
                for c in hand
            )
            total_power_res = floating + available_pitch
            for idx, card in enumerate(hand):
                meta = GameSimulator.extract_card_meta(card)
                if self._card_type(card, meta) not in ("DR", "DEFENSE REACTION"):
                    continue
                cost = int(meta.get("cost", 0))
                if total_power_res - int(meta.get("pitch", 0)) >= cost or floating >= cost:
                    actions.append({
                        "type": "defense_reaction",
                        "name": meta["name"],
                        "cardNumber": meta.get("name"),
                        "card_index": idx,
                        "slot_idx": idx,
                        "is_arsenal": False,
                        "mode": 28,
                        "cost": cost,
                        "defense": int(meta.get("defense", 3) or 3),
                        "cards": [card],
                        "raw": card,
                    })
            for ars_idx, card in enumerate(state.get("playerArsenal", [])):
                meta = GameSimulator.extract_card_meta(card)
                if self._card_type(card, meta) not in ("DR", "DEFENSE REACTION"):
                    continue
                cost = int(meta.get("cost", 0))
                if total_power_res >= cost:
                    actions.append({
                        "type": "defense_reaction",
                        "name": meta["name"],
                        "cardNumber": meta.get("name"),
                        "card_index": ars_idx,
                        "slot_idx": ars_idx,
                        "is_arsenal": True,
                        "mode": 28,
                        "cost": cost,
                        "defense": int(meta.get("defense", 3) or 3),
                        "cards": [card],
                        "raw": card,
                    })

        elif phase in ("ARS", "ARSENAL"):
            actions.append({"type": "pass_priority", "mode": 31})
            if not state.get("playerArsenal"):
                for idx, card in enumerate(state.get("playerHand", [])):
                    meta = GameSimulator.extract_card_meta(card)
                    actions.append({
                        "type": "arsenal",
                        "name": meta["name"],
                        "cardNumber": meta.get("name"),
                        "card_index": idx,
                        "slot_idx": idx,
                        "mode": 4,
                        "raw": card,
                    })

        else:
            actions.append({"type": "pass_priority", "mode": 31})

        return actions

    def _upkeep_and_swap(self, state: ImmutableGameState, first_turn: bool = False) -> ImmutableGameState:
        """
        Executa a fase de fim de turno / upkeep:
        - Cartas de pitch vão para o fundo da biblioteca (CR 4.4.3c)
        - Jogador que encerrou o turno compra até o intellect (4 cartas); oponente só compra no Turno 0 (CR 4.4.3f)
        - Inverte a perspectiva dos jogadores (troca atacante/defensor)
        """
        # Jogador 1 (que terminou o turno)
        p1_hand = list(state.get("playerHand", []))
        p1_deck = list(state.get("playerDeck", []))
        p1_pitch = list(state.get("playerPitch", []))

        # Pitch vai para o fundo do deck
        p1_deck.extend(p1_pitch)

        # Draw até 4 cartas
        intellect = 4
        needed = max(0, intellect - len(p1_hand))
        if needed > 0 and p1_deck:
            draw_n = min(needed, len(p1_deck))
            p1_hand.extend(p1_deck[:draw_n])
            p1_deck = p1_deck[draw_n:]

        # Jogador 2 (oponente): pitch volta ao fundo (CR 4.4.3c); só compra até intellect no Turno 0 (CR 4.4.3f)
        p2_hand = list(state.get("opponentHand", []))
        p2_deck = list(state.get("opponentDeck", []))
        p2_pitch = list(state.get("opponentPitch", []))
        p2_deck.extend(p2_pitch)

        if first_turn:
            needed_p2 = max(0, intellect - len(p2_hand))
            if needed_p2 > 0 and p2_deck:
                draw_n2 = min(needed_p2, len(p2_deck))
                p2_hand.extend(p2_deck[:draw_n2])
                p2_deck = p2_deck[draw_n2:]

        # Nova perspectiva invertida (o antigo P2 agora é o jogador ativo)
        updates = {
            "playerHealth": state.get("opponentHealth", 40),
            "yourHealth": state.get("opponentHealth", 40),
            "opponentHealth": state.get("playerHealth", 40),
            "theirHealth": state.get("playerHealth", 40),
            "playerHand": tuple(p2_hand),
            "opponentHand": tuple(p1_hand),
            "playerDeck": tuple(p2_deck),
            "opponentDeck": tuple(p1_deck),
            "playerEquipment": state.get("opponentEquipment", tuple()),
            "opponentEquipment": state.get("playerEquipment", tuple()),
            "playerWeapons": self._reset_weapons(state.get("opponentWeapons", tuple())),
            "opponentWeapons": self._reset_weapons(state.get("playerWeapons", tuple())),
            "playerPitch": tuple(),
            "opponentPitch": tuple(),
            "playerDiscard": state.get("opponentDiscard", tuple()),
            "opponentDiscard": state.get("playerDiscard", tuple()),
            "playerArsenal": state.get("opponentArsenal", tuple()),
            "opponentArsenal": state.get("playerArsenal", tuple()),
            "playerHero": state.get("opponentHero", "hero2"),
            "opponentHero": state.get("playerHero", "hero1"),
            "turnPhase": "M",
            "phase": "M",
            "playerAP": 1,
            "actionPoints": 1,
            "playerResources": (0, 0),
            "opponentHandCount": len(p1_hand),
            "theirHandCount": len(p1_hand),
            "combatChainPower": 0,
            "activeChainLink": ImmutableGameState({}),
            "combatChain": tuple(),
            "currentChainLink": 0,
        }
        return state.without("_simulated_projected_damage", "currentAttackBuff").replace(**updates)

    def _swap_perspective(self, state: ImmutableGameState, target_phase: str, clear_combat: bool = False) -> ImmutableGameState:
        """Inverte perspectiva entre atacante e defensor mantendo ou limpando a combat chain."""
        updates = {
            "playerHealth": state.get("opponentHealth", 40),
            "yourHealth": state.get("opponentHealth", 40),
            "opponentHealth": state.get("playerHealth", 40),
            "theirHealth": state.get("playerHealth", 40),
            "playerHand": state.get("opponentHand", tuple()),
            "opponentHand": state.get("playerHand", tuple()),
            "playerDeck": state.get("opponentDeck", tuple()),
            "opponentDeck": state.get("playerDeck", tuple()),
            "playerEquipment": state.get("opponentEquipment", tuple()),
            "opponentEquipment": state.get("playerEquipment", tuple()),
            "playerWeapons": state.get("opponentWeapons", tuple()),
            "opponentWeapons": state.get("playerWeapons", tuple()),
            "playerPitch": state.get("opponentPitch", tuple()),
            "opponentPitch": state.get("playerPitch", tuple()),
            "playerDiscard": state.get("opponentDiscard", tuple()),
            "opponentDiscard": state.get("playerDiscard", tuple()),
            "playerArsenal": state.get("opponentArsenal", tuple()),
            "opponentArsenal": state.get("playerArsenal", tuple()),
            "playerHero": state.get("opponentHero", "hero2"),
            "opponentHero": state.get("playerHero", "hero1"),
            "turnPhase": target_phase,
            "phase": target_phase,
            "opponentHandCount": len(state.get("playerHand", tuple())),
            "theirHandCount": len(state.get("playerHand", tuple())),
        }
        if clear_combat:
            updates["combatChainPower"] = 0
            updates["activeChainLink"] = ImmutableGameState({})
            return state.without("_simulated_projected_damage", "currentAttackBuff").replace(**updates)
        return state.replace(**updates)

    def _swap_perspective_for_defense(self, state: ImmutableGameState) -> ImmutableGameState:
        """Inverte a perspectiva temporariamente para o defensor escolher seus bloqueios."""
        return self._swap_perspective(state, "B", clear_combat=False)

    def _swap_perspective_back_to_attacker(self, state: ImmutableGameState, has_go_again: bool) -> ImmutableGameState:
        """Retorna a perspectiva para o atacante após a resolução do combate."""
        return self._swap_perspective(state, "M", clear_combat=True)

    def _run_search(
        self,
        engine: Any,
        state: ImmutableGameState,
        legal_actions: List[Dict[str, Any]],
        num_sims: int,
        state_vec: np.ndarray,
        training_mode: bool,
        use_ismcts: bool,
    ) -> Tuple[int, np.ndarray, Optional[np.ndarray]]:
        """Executa MCTSEngine ou ISMCTSEngine (com opponentHand mascarada) e extrai policy_k."""
        opp_cnt = len(state.get("opponentHand", ()))
        search_state = state.replace(opponentHand=tuple(), opponentHandCount=opp_cnt, theirHandCount=opp_cnt)
        if use_ismcts:
            best_idx, policy_probs, _ = engine.search_single_tree_ismcts(
                search_state, legal_actions, num_simulations=num_sims, training_mode=training_mode
            )
        else:
            best_idx, policy_probs = engine.search(
                search_state, legal_actions, num_simulations=num_sims, training_mode=training_mode,
                state_vec=state_vec, adaptive_budget=False,
            )
        if not policy_probs.any() or sum(policy_probs) == 0:
            policy_probs = np.ones(32, dtype=np.float32) / 32.0
        raw_pk = getattr(engine, "last_policy_k", None)
        policy_k = raw_pk.copy() if isinstance(raw_pk, np.ndarray) else None
        full_policy = np.zeros(32, dtype=np.float32)
        full_policy[:min(32, len(policy_probs))] = policy_probs[:32]
        return best_idx, full_policy, policy_k

    def _maybe_arsenal_and_end_turn(
        self,
        state: ImmutableGameState,
        active_player: int,
        engine: Any,
        trajectory: List[Any],
        training_mode: bool,
        use_ismcts: bool,
        first_turn: bool = False,
    ) -> Tuple[ImmutableGameState, int]:
        """Executa janela Phase ARS se mão não-vazia e arsenal vazio, depois faz upkeep e troca turno."""
        if state.get("playerHand") and not state.get("playerArsenal"):
            ars_state = state.replace(turnPhase="ARS", phase="ARS")
            ars_actions = self._get_legal_actions(ars_state)
            if len(ars_actions) > 1:
                ars_vec = FaBPolicyValueNetwork.extract_state_vector(ars_state)
                ars_sims = calculate_adaptive_mcts_budget(
                    base_sims=max(3, self.mcts_sims // 2), legal_actions=ars_actions, state=ars_state
                )
                ars_best, ars_policy, ars_pk = self._run_search(
                    engine, ars_state, ars_actions, ars_sims, ars_vec, training_mode, use_ismcts
                )
                ars_dec = build_decision(ars_state, candidates=ars_actions, include_pass=False, player_id=active_player)
                ars_eval = float(ars_state.get("playerHealth", 40)) - float(ars_state.get("opponentHealth", 40))
                trajectory.append(_TrajectoryStep((ars_vec, ars_policy, active_player, ars_eval, 0.0, 0.0), decision=ars_dec, policy_k=ars_pk))
                chosen = ars_actions[ars_best if ars_best < len(ars_actions) else 0]
                if chosen.get("type") == "arsenal":
                    hand = list(ars_state.get("playerHand", ()))
                    c_idx = int(chosen.get("card_index", -1))
                    if 0 <= c_idx < len(hand):
                        ars_card = hand.pop(c_idx)
                        state = ars_state.replace(
                            playerHand=tuple(hand),
                            playerArsenal=(ars_card,),
                            playerArse=(ars_card,),
                        )
        state = self._upkeep_and_swap(state, first_turn=first_turn)
        return state, (2 if active_player == 1 else 1)

    def play_game(
        self,
        deck1: str,
        deck2: str,
        opp_model: Optional[FaBPolicyValueNetwork] = None,
        seed: Optional[int] = None,
        training_mode: Optional[bool] = None,
        use_ismcts: Optional[bool] = None,
    ) -> Tuple[List[Any], int]:
        """
        Executa uma partida completa e retorna a trajetória e o vencedor:
        winner = 1 (P1 venceu), 2 (P2 venceu), ou 0 (empate/timeout).
        Suporta rede de oponente distinta (opp_model) para arenas entre checkpoints.
        """
        eff_training_mode = self.training_mode if training_mode is None else bool(training_mode)
        eff_use_ismcts = self.use_ismcts if use_ismcts is None else bool(use_ismcts)

        state = self._init_state(deck1, deck2, seed=seed)

        p2_model = opp_model or self.opp_model
        if eff_use_ismcts:
            mcts1 = ISMCTSEngine(self.model, device=self.device, num_worlds=1, concurrency_mode="sequential")
            mcts2 = ISMCTSEngine(p2_model, device=self.device, num_worlds=1, concurrency_mode="sequential")
        else:
            mcts1 = MCTSEngine(self.model, device=self.device)
            mcts2 = MCTSEngine(p2_model, device=self.device)

        trajectory = []
        step_iters = 0
        turn_swaps = 0
        turn_actions = 0
        active_player = 1  # 1 ou 2

        # Loop de turnos reais (até 120 trocas de turno, com guarda de 400 iterações totais e 20 ações/turno)
        while (
            state.get("playerHealth", 40) > 0
            and state.get("opponentHealth", 40) > 0
            and turn_swaps < 120
            and step_iters < 400
        ):
            step_iters += 1
            phase = str(state.get("turnPhase", state.get("phase", "M"))).upper()

            # ── 1. Fase Principal de Ataque (M) ──────────────────────
            if phase in ("M", "MAIN"):
                legal_actions = self._get_legal_actions(state)
                mcts = mcts1 if active_player == 1 else mcts2

                vec = FaBPolicyValueNetwork.extract_state_vector(state)
                adaptive_sims = calculate_adaptive_mcts_budget(
                    base_sims=self.mcts_sims,
                    legal_actions=legal_actions,
                    state=state,
                )
                best_idx, full_policy, policy_k = self._run_search(
                    mcts, state, legal_actions, adaptive_sims, vec, eff_training_mode, eff_use_ismcts
                )
                decision = build_decision(state, candidates=legal_actions, include_pass=False, player_id=active_player)

                action_idx = best_idx if best_idx < len(legal_actions) else 0
                action = legal_actions[action_idx]

                pre_p_hp = float(state.get("playerHealth", 40))
                pre_o_hp = float(state.get("opponentHealth", 40))
                board_eval = pre_p_hp - pre_o_hp

                if action.get("type") == "pass_priority" or turn_actions >= 20:
                    # Fim do turno do jogador ativo: Phase ARS opcional -> upkeep e passa a vez
                    trajectory.append(_TrajectoryStep((vec, full_policy, active_player, board_eval, 0.0, 0.0), decision=decision, policy_k=policy_k))
                    state, active_player = self._maybe_arsenal_and_end_turn(
                        state, active_player, mcts, trajectory, eff_training_mode, eff_use_ismcts,
                        first_turn=(turn_swaps == 0),
                    )
                    turn_swaps += 1
                    turn_actions = 0
                else:
                    turn_actions += 1
                    # Marca arma como usada neste turno (once-per-turn)
                    if action.get("type") == "weapon":
                        w_idx = int(action.get("slot_idx", -1))
                        weps = list(state.get("playerWeapons", ()))
                        if 0 <= w_idx < len(weps) and isinstance(weps[w_idx], Mapping):
                            w_upd = dict(weps[w_idx])
                            w_upd["used"] = True
                            weps[w_idx] = ImmutableGameState(w_upd)
                            state = state.replace(playerWeapons=tuple(weps))

                    # Executa o ataque via GameSimulator sem liquidar dano heurístico antecipado
                    has_go_again = bool(action.get("has_go_again", False))
                    state, _ = GameSimulator.simulate_step(
                        state, action, with_vector=False, resolve_combat_heuristically=False
                    )
                    post_o_hp = float(state.get("opponentHealth", pre_o_hp))
                    step_dmg = max(0.0, pre_o_hp - post_o_hp)
                    step_delta_hp = (float(state.get("playerHealth", pre_p_hp)) - post_o_hp) - (pre_p_hp - pre_o_hp)
                    atk_traj_idx = len(trajectory)
                    trajectory.append(_TrajectoryStep((vec, full_policy, active_player, board_eval, step_delta_hp, step_dmg), decision=decision, policy_k=policy_k))

                    # Verifica letalidade imediata pós-ataque
                    if state.get("opponentHealth", 40) <= 0:
                        break

                    # ── 2. Fase de Bloqueio (B) — Multi-card iterativo (CR 7.3.2) ─
                    defending_player = 2 if active_player == 1 else 1
                    state = self._swap_perspective_for_defense(state)
                    pre_block_state = state
                    def_mcts = mcts2 if defending_player == 2 else mcts1
                    base_def_sims = max(3, self.mcts_sims // 2)
                    def_pre_p_hp = float(state.get("playerHealth", 40))

                    blocked_cards: List[Any] = []
                    def_traj_indices: List[int] = []
                    max_blocks = 6
                    for _ in range(max_blocks):
                        def_actions = self._get_legal_actions(state)
                        if len(def_actions) <= 1 and blocked_cards:
                            break
                        def_vec = FaBPolicyValueNetwork.extract_state_vector(state)
                        adaptive_def_sims = calculate_adaptive_mcts_budget(
                            base_sims=base_def_sims,
                            legal_actions=def_actions,
                            state=state,
                        )
                        def_best_idx, def_full_policy, def_policy_k = self._run_search(
                            def_mcts, state, def_actions, adaptive_def_sims, def_vec, eff_training_mode, eff_use_ismcts
                        )
                        def_decision = build_decision(state, candidates=def_actions, include_pass=False, player_id=defending_player)

                        def_idx = def_best_idx if def_best_idx < len(def_actions) else 0
                        def_action = def_actions[def_idx]
                        def_board_eval = float(state.get("playerHealth", 40)) - float(state.get("opponentHealth", 40))

                        def_traj_indices.append(len(trajectory))
                        trajectory.append(_TrajectoryStep((def_vec, def_full_policy, defending_player, def_board_eval, 0.0, 0.0), decision=def_decision, policy_k=def_policy_k))

                        if def_action.get("type") == "pass_priority":
                            break

                        blocked_cards.extend(def_action.get("cards") or ())
                        chain = dict(state.get("activeChainLink", {}))
                        new_def = int(chain.get("totalDefense", 0) or 0) + int(def_action.get("defense", 0) or 0)
                        chain["totalDefense"] = new_def
                        chain["defense"] = new_def
                        chain["block"] = new_def
                        loop_updates: Dict[str, Any] = {}
                        if def_action.get("is_equipment"):
                            chain["blockedEquipSlots"] = tuple(chain.get("blockedEquipSlots", ())) + (int(def_action.get("slot_idx", -1)),)
                        else:
                            b_hand = list(state.get("playerHand", ()))
                            b_disc = list(state.get("playerDiscard", ()))
                            s_idx = int(def_action.get("slot_idx", -1))
                            if 0 <= s_idx < len(b_hand):
                                b_disc.append(b_hand.pop(s_idx))
                            loop_updates["playerHand"] = tuple(b_hand)
                            loop_updates["playerDiscard"] = tuple(b_disc)
                            chain["handCardsBlocked"] = int(chain.get("handCardsBlocked", 0) or 0) + 1
                            if def_action.get("is_action_card"):
                                chain["actionCardsBlocked"] = int(chain.get("actionCardsBlocked", 0) or 0) + 1
                        loop_updates["activeChainLink"] = ImmutableGameState(chain)
                        state = state.replace(**loop_updates)

                    # Resolução única do bloqueio acumulado (evita dupla subtração de dano)
                    final_def_action = {"type": "block", "cards": blocked_cards} if blocked_cards else {"type": "pass_priority", "mode": 31}
                    state = GameSimulator.simulate_defense(pre_block_state, final_def_action)
                    def_post_p_hp = float(state.get("playerHealth", def_pre_p_hp))
                    def_step_delta_hp = def_post_p_hp - def_pre_p_hp
                    if def_traj_indices:
                        last_def_i = def_traj_indices[-1]
                        t_step = trajectory[last_def_i]
                        trajectory[last_def_i] = _TrajectoryStep((t_step[0], t_step[1], t_step[2], t_step[3], def_step_delta_hp, 0.0), decision=t_step.decision, policy_k=t_step.policy_k)

                    # ── 3. Fase de Attack Reaction (A) se atacante tiver AR jogável ─
                    ar_state = self._swap_perspective(state, "A", clear_combat=False)
                    ar_actions = self._get_legal_actions(ar_state)
                    if len(ar_actions) > 1:
                        ar_vec = FaBPolicyValueNetwork.extract_state_vector(ar_state)
                        ar_sims = calculate_adaptive_mcts_budget(
                            base_sims=base_def_sims, legal_actions=ar_actions, state=ar_state
                        )
                        ar_best, ar_policy, ar_pk = self._run_search(
                            mcts, ar_state, ar_actions, ar_sims, ar_vec, eff_training_mode, eff_use_ismcts
                        )
                        ar_dec = build_decision(ar_state, candidates=ar_actions, include_pass=False, player_id=active_player)
                        ar_chosen = ar_actions[ar_best if ar_best < len(ar_actions) else 0]
                        ar_eval = float(ar_state.get("playerHealth", 40)) - float(ar_state.get("opponentHealth", 40))
                        ar_dmg = 0.0
                        if ar_chosen.get("type") == "attack_reaction":
                            cost = int(ar_chosen.get("cost", 0))
                            is_ars = bool(ar_chosen.get("is_arsenal", False))
                            c_idx = int(ar_chosen.get("card_index", -1))
                            hand, pitch_z, flt = self._pay_reaction_cost(ar_state, cost, skip_hand_idx=-1 if is_ars else c_idx)
                            discard_z = list(ar_state.get("playerDiscard", ()))
                            ars_z = list(ar_state.get("playerArsenal", ()))
                            if is_ars and 0 <= c_idx < len(ars_z):
                                discard_z.append(ars_z.pop(c_idx))
                            elif not is_ars and ar_chosen.get("raw") in hand:
                                hand.remove(ar_chosen.get("raw"))
                                discard_z.append(ar_chosen.get("raw"))
                            chain = dict(ar_state.get("activeChainLink", {}))
                            bonus = int(ar_chosen.get("power", 3) or 3)
                            new_pwr = int(chain.get("totalPower", ar_state.get("combatChainPower", 0))) + bonus
                            total_def = int(chain.get("totalDefense", 0))
                            prev_proj = int(ar_state.get("_simulated_projected_damage", 0))
                            new_proj = max(0, new_pwr - total_def)
                            extra_dmg = max(0, new_proj - prev_proj)
                            new_opp_hp = max(0, int(ar_state.get("opponentHealth", 40)) - extra_dmg)
                            chain["totalPower"] = new_pwr
                            chain["power"] = new_pwr
                            ar_dmg = float(extra_dmg)
                            ar_state = ar_state.replace(
                                playerHand=tuple(hand),
                                playerPitch=tuple(pitch_z),
                                playerDiscard=tuple(discard_z),
                                playerArsenal=tuple(ars_z),
                                playerResources=(flt, 0),
                                combatChainPower=new_pwr,
                                activeChainLink=ImmutableGameState(chain),
                                opponentHealth=new_opp_hp,
                                theirHealth=new_opp_hp,
                                _simulated_projected_damage=new_proj,
                            )
                        trajectory.append(_TrajectoryStep((ar_vec, ar_policy, active_player, ar_eval, ar_dmg, ar_dmg), decision=ar_dec, policy_k=ar_pk))
                        state = self._swap_perspective(ar_state, "D", clear_combat=False)
                    else:
                        state = state.replace(turnPhase="D", phase="D")

                    # ── 4. Fase de Defense Reaction (D) se defensor tiver DR jogável ─
                    dr_actions = self._get_legal_actions(state)
                    if len(dr_actions) > 1:
                        dr_vec = FaBPolicyValueNetwork.extract_state_vector(state)
                        dr_sims = calculate_adaptive_mcts_budget(
                            base_sims=base_def_sims, legal_actions=dr_actions, state=state
                        )
                        dr_best, dr_policy, dr_pk = self._run_search(
                            def_mcts, state, dr_actions, dr_sims, dr_vec, eff_training_mode, eff_use_ismcts
                        )
                        dr_dec = build_decision(state, candidates=dr_actions, include_pass=False, player_id=defending_player)
                        dr_chosen = dr_actions[dr_best if dr_best < len(dr_actions) else 0]
                        dr_pre_hp = float(state.get("playerHealth", 40))
                        dr_eval = dr_pre_hp - float(state.get("opponentHealth", 40))
                        if dr_chosen.get("type") == "defense_reaction":
                            cost = int(dr_chosen.get("cost", 0))
                            is_ars = bool(dr_chosen.get("is_arsenal", False))
                            c_idx = int(dr_chosen.get("card_index", -1))
                            hand, pitch_z, flt = self._pay_reaction_cost(state, cost, skip_hand_idx=-1 if is_ars else c_idx)
                            state = state.replace(
                                playerHand=tuple(hand),
                                playerPitch=tuple(pitch_z),
                                playerResources=(flt, 0),
                            )
                            state = GameSimulator.simulate_defense(state, dr_chosen)
                        dr_delta_hp = float(state.get("playerHealth", dr_pre_hp)) - dr_pre_hp
                        trajectory.append(_TrajectoryStep((dr_vec, dr_policy, defending_player, dr_eval, dr_delta_hp, 0.0), decision=dr_dec, policy_k=dr_pk))

                    # Retorna perspectiva para o atacante e atualiza dano real causado no passo do ataque
                    state = self._swap_perspective_back_to_attacker(state, has_go_again=has_go_again)
                    post_p_hp = float(state.get("playerHealth", pre_p_hp))
                    post_o_hp = float(state.get("opponentHealth", pre_o_hp))
                    step_dmg = max(0.0, pre_o_hp - post_o_hp)
                    step_delta_hp = (post_p_hp - post_o_hp) - (pre_p_hp - pre_o_hp)
                    trajectory[atk_traj_idx] = _TrajectoryStep((vec, full_policy, active_player, board_eval, step_delta_hp, step_dmg), decision=decision, policy_k=policy_k)

                    if state.get("opponentHealth", 40) <= 0:
                        break

                    # Se o ataque não tinha go-again ou se os APs acabaram, Phase ARS opcional e passa a vez
                    if not has_go_again or state.get("playerAP", 0) <= 0:
                        state, active_player = self._maybe_arsenal_and_end_turn(
                            state, active_player, mcts, trajectory, eff_training_mode, eff_use_ismcts,
                            first_turn=(turn_swaps == 0),
                        )
                        turn_swaps += 1
                        turn_actions = 0

            else:
                # Fallback para fases não mapeadas
                state = self._upkeep_and_swap(state, first_turn=(turn_swaps == 0))
                turn_swaps += 1
                turn_actions = 0
                active_player = 2 if active_player == 1 else 1

        # Determinação do vencedor terminal
        # playerHealth refere-se a quem terminou com a perspectiva ativa
        p_active_hp = state.get("playerHealth", 40)
        p_inactive_hp = state.get("opponentHealth", 40)

        if active_player == 1:
            p1_hp = p_active_hp
            p2_hp = p_inactive_hp
        else:
            p1_hp = p_inactive_hp
            p2_hp = p_active_hp

        if p2_hp <= 0 and p1_hp > 0:
            winner = 1
        elif p1_hp <= 0 and p2_hp > 0:
            winner = 2
        elif p1_hp > p2_hp:
            winner = 1
        elif p2_hp > p1_hp:
            winner = 2
        else:
            winner = 0

        return trajectory, winner