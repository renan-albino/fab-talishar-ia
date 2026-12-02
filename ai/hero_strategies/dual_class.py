"""
ai/hero_strategies/dual_class.py
================================
Estratégias para heróis de classe dupla (Outbreak e expansões híbridas):
- HuxleyStrategy (Assassin + Mechanologist)
- CogwardenStrategy (Mechanologist + Ranger)
- DualAzaleaStrategy (Assassin + Ranger)
"""

from functools import lru_cache
from typing import Optional, List, Tuple, Dict, Any, Set, Union
from .base import (
    HeroStrategy,
    TurnPlan,
    is_resource_or_gem_card,
    KNOWN_AMBUSH_CARDS,
    DANGEROUS_ON_HITS,
)


class HuxleyStrategy(HeroStrategy):
    """
    Estratégia especializada para Huxley / Huxley, Racketeer (Assassin + Mechanologist).
    Combina Boost de Mechanologist com mecânicas de Stealth, Flick e Contratos de Assassin.
    """
    is_heavy_hero: bool = False

    @lru_cache(maxsize=1024)
    def evaluate_attack_card(self, card_name: str, power: int, cost: int, has_go_again: bool, pitch: int) -> float:
        score = super().evaluate_attack_card(card_name, power, cost, has_go_again, pitch)
        c_low = card_name.lower()
        if any(k in c_low for k in ["zero_to_sixty", "zipper", "throttle", "boost", "t_bone", "expedite"]):
            score += 3.5
        if any(k in c_low for k in ["stealth", "contract", "surgical", "leave_no_witnesses", "sneak", "infiltrate", "flick"]):
            score += 4.0
        return score

    def should_boost(self, card_name: str, hand_size: int, deck_size: int) -> bool:
        return deck_size > 6

    def should_crank(self, item_name: str, has_actions_left: bool) -> bool:
        return True

    def evaluate_weapon_attack(self, card_name: str, floating_res: int, total_res: int, has_hand_attacks: bool, **kwargs) -> float:
        c_low = card_name.lower()
        if any(k in c_low for k in ["bite", "peeler", "dagger", "stiletto", "pistol"]):
            score = 5.0 + (2.0 if floating_res >= 1 else 0.0)
            return score + (2.0 if not has_hand_attacks else 0.0)
        return super().evaluate_weapon_attack(card_name, floating_res, total_res, has_hand_attacks, **kwargs)

    def analyze_turn_plan(self, state: dict) -> TurnPlan:
        my_hp = int(state.get("playerHealth", 20))
        hand = state.get("playerHand", [])
        deck_size = int(state.get("deckCount", state.get("playerDeckCount", 20)))
        active_chain = state.get("activeChainLink") or {}
        opp_power = int(active_chain.get("totalPower", state.get("combatChainPower", 0)))
        incoming_name = str(active_chain.get("cardNumber", "")).lower()

        is_fatal = (my_hp - opp_power) <= 0
        has_dangerous_on_hit = any(oh in incoming_name for oh in DANGEROUS_ON_HITS)

        if self.should_trigger_survival_block(my_hp, opp_power, is_fatal, has_dangerous_on_hit, hand):
            return TurnPlan(
                plan_type="SURVIVAL_BLOCK",
                can_absorb_damage=False,
                max_block_cards=len(hand),
                reason="Huxley survival mode: blocking critical or fatal damage"
            )

        key_cards = [
            c for c in hand
            if any(k in str(c.get("cardNumber") or c.get("name", "")).lower()
                   for k in ["boost", "stealth", "contract", "surgical", "zero_to_sixty", "zipper"])
        ]
        if key_cards and my_hp >= 10 and not has_dangerous_on_hit and deck_size > 6:
            c_name = str(key_cards[0].get("cardNumber") or key_cards[0].get("name", ""))
            reserved: Set[str] = {c_name}
            reserved_in_hand = [c for c in hand if str(c.get("cardNumber") or c.get("name", "")) in reserved]
            max_blocks = max(0, len(hand) - len(reserved_in_hand))
            return TurnPlan(
                plan_type="HUXLEY_TEMPO_ATTACK",
                can_absorb_damage=True,
                max_block_cards=max_blocks,
                reserved_cards_for_turn=reserved,
                reason="Huxley dual-class tempo: reserving boost/stealth engine"
            )

        return TurnPlan(
            plan_type="TEMPO_PIVOT",
            can_absorb_damage=my_hp > 12,
            max_block_cards=max(1, len(hand) - 1),
            reason="Huxley baseline tempo"
        )


class CogwardenStrategy(HeroStrategy):
    """
    Estratégia especializada para A-01, First Cogwarden (Mechanologist + Ranger).
    Combina arsenal e flechas de Ranger com Boost, Crank de itens e Cogs de Mechanologist.
    """
    is_heavy_hero: bool = False

    @lru_cache(maxsize=1024)
    def evaluate_attack_card(self, card_name: str, power: int, cost: int, has_go_again: bool, pitch: int) -> float:
        score = super().evaluate_attack_card(card_name, power, cost, has_go_again, pitch)
        c_low = card_name.lower()
        if any(k in c_low for k in ["arrow", "harpoon", "bolt", "shot"]):
            score += 5.0
        if any(k in c_low for k in ["boost", "zero_to_sixty", "zipper", "throttle", "cog"]):
            score += 3.5
        return score

    def should_boost(self, card_name: str, hand_size: int, deck_size: int) -> bool:
        return deck_size > 6

    def should_crank(self, item_name: str, has_actions_left: bool) -> bool:
        return True

    def evaluate_arsenal_card(self, card_info: dict, db_entry: dict = None) -> float:
        c_name = str(card_info.get("name") or card_info.get("cardNumber", "")).lower()
        pitch = int(card_info.get("pitch", 1))

        if is_resource_or_gem_card(c_name, card_info, db_entry):
            return -9999.0

        if any(k in c_name for k in ["down_and_dirty", "ambush"]) or c_name in KNOWN_AMBUSH_CARDS:
            return 16.0

        if any(k in c_name for k in ["arrow", "harpoon", "bolt", "shot"]):
            return 25.0 if pitch == 1 else 18.0

        if any(k in c_name for k in ["cog", "item", "script", "three_of_a_kind"]):
            return 14.0

        return super().evaluate_arsenal_card(card_info, db_entry)

    def evaluate_weapon_attack(self, card_name: str, floating_res: int, total_res: int, has_hand_attacks: bool, **kwargs) -> float:
        c_low = card_name.lower()
        if any(k in c_low for k in ["bow", "harpoon", "cannon", "gun", "cog"]):
            score = 4.0 + (2.0 if floating_res >= 1 else 0.0)
            return score + (2.0 if not has_hand_attacks else 0.0)
        return super().evaluate_weapon_attack(card_name, floating_res, total_res, has_hand_attacks, **kwargs)

    def analyze_turn_plan(self, state: dict) -> TurnPlan:
        my_hp = int(state.get("playerHealth", 20))
        hand = state.get("playerHand", [])
        arsenal = state.get("playerArsenal") or state.get("playerArse") or []
        active_chain = state.get("activeChainLink") or {}
        opp_power = int(active_chain.get("totalPower", state.get("combatChainPower", 0)))
        incoming_name = str(active_chain.get("cardNumber", "")).lower()

        is_fatal = (my_hp - opp_power) <= 0
        has_dangerous_on_hit = any(oh in incoming_name for oh in DANGEROUS_ON_HITS)

        if self.should_trigger_survival_block(my_hp, opp_power, is_fatal, has_dangerous_on_hit, hand):
            return TurnPlan(
                plan_type="SURVIVAL_BLOCK",
                can_absorb_damage=False,
                max_block_cards=len(hand),
                reason="Cogwarden survival mode: blocking critical or fatal damage"
            )

        has_arsenal_arrow = any(
            any(k in str(c.get("cardNumber") or c.get("name", "")).lower() for k in ["arrow", "harpoon", "bolt"])
            for c in arsenal
        )
        if has_arsenal_arrow and my_hp >= 10 and not has_dangerous_on_hit:
            return TurnPlan(
                plan_type="COGWARDEN_ARROW_ASSAULT",
                can_absorb_damage=True,
                max_block_cards=max(0, len(hand) - 2),
                reason="Cogwarden loaded arsenal: firing arrow with mech boost support"
            )

        return TurnPlan(
            plan_type="TEMPO_PIVOT",
            can_absorb_damage=my_hp > 12,
            max_block_cards=max(1, len(hand) - 1),
            reason="Cogwarden baseline tempo"
        )


class DualAzaleaStrategy(HeroStrategy):
    """
    Estratégia especializada para Azalea, Ace of Spades / Lone Vigilante (Assassin + Ranger).
    Combina arsenal/flechas de Ranger com daggers, stealth e hit effects punitivos de Assassin.
    """
    is_heavy_hero: bool = False

    @lru_cache(maxsize=1024)
    def evaluate_attack_card(self, card_name: str, power: int, cost: int, has_go_again: bool, pitch: int) -> float:
        score = super().evaluate_attack_card(card_name, power, cost, has_go_again, pitch)
        c_low = card_name.lower()
        if any(k in c_low for k in ["arrow", "harpoon", "bolt", "ace", "spades"]):
            score += 5.5
        if any(k in c_low for k in ["stealth", "contract", "surgical", "vigilante", "punish", "hit"]):
            score += 4.5
        return score

    def evaluate_arsenal_card(self, card_info: dict, db_entry: dict = None) -> float:
        c_name = str(card_info.get("name") or card_info.get("cardNumber", "")).lower()
        pitch = int(card_info.get("pitch", 1))

        if is_resource_or_gem_card(c_name, card_info, db_entry):
            return -9999.0

        if any(k in c_name for k in ["down_and_dirty", "ambush"]) or c_name in KNOWN_AMBUSH_CARDS:
            return 16.0

        if any(k in c_name for k in ["arrow", "harpoon", "bolt", "ace"]):
            return 25.0 if pitch == 1 else 18.0

        if any(k in c_name for k in ["sink_below", "fate_foreseen", "stealth", "contract"]):
            return 15.0

        return super().evaluate_arsenal_card(card_info, db_entry)

    def evaluate_weapon_attack(self, card_name: str, floating_res: int, total_res: int, has_hand_attacks: bool, **kwargs) -> float:
        c_low = card_name.lower()
        if any(k in c_low for k in ["bow", "death_dealer", "sandscour", "dagger", "bite", "peeler"]):
            score = 4.5 + (2.0 if floating_res >= 1 else 0.0)
            return score + (2.0 if not has_hand_attacks else 0.0)
        return super().evaluate_weapon_attack(card_name, floating_res, total_res, has_hand_attacks, **kwargs)

    def analyze_turn_plan(self, state: dict) -> TurnPlan:
        my_hp = int(state.get("playerHealth", 20))
        hand = state.get("playerHand", [])
        arsenal = state.get("playerArsenal") or state.get("playerArse") or []
        active_chain = state.get("activeChainLink") or {}
        opp_power = int(active_chain.get("totalPower", state.get("combatChainPower", 0)))
        incoming_name = str(active_chain.get("cardNumber", "")).lower()

        is_fatal = (my_hp - opp_power) <= 0
        has_dangerous_on_hit = any(oh in incoming_name for oh in DANGEROUS_ON_HITS)

        if self.should_trigger_survival_block(my_hp, opp_power, is_fatal, has_dangerous_on_hit, hand):
            return TurnPlan(
                plan_type="SURVIVAL_BLOCK",
                can_absorb_damage=False,
                max_block_cards=len(hand),
                reason="Dual Azalea survival mode: blocking critical or fatal damage"
            )

        has_arrow = any(
            any(k in str(c.get("cardNumber") or c.get("name", "")).lower() for k in ["arrow", "bolt", "harpoon"])
            for c in arsenal
        )
        has_assassin_power = any(
            any(k in str(c.get("cardNumber") or c.get("name", "")).lower() for k in ["contract", "stealth", "surgical"])
            for c in hand
        )

        if (has_arrow or has_assassin_power) and my_hp >= 10 and not has_dangerous_on_hit:
            return TurnPlan(
                plan_type="DUAL_AZALEA_PUNISH",
                can_absorb_damage=True,
                max_block_cards=max(0, len(hand) - 2),
                reason="Dual Azalea tempo: punishing opponent with arrow or stealth contract"
            )

        return TurnPlan(
            plan_type="TEMPO_PIVOT",
            can_absorb_damage=my_hp > 12,
            max_block_cards=max(1, len(hand) - 1),
            reason="Dual Azalea baseline tempo"
        )
