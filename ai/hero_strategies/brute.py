"""
ai/hero_strategies/brute.py
===========================
Estratégia para a classe Brute (Rhinar, Kayo, Levia, Baalghor, etc.).
Prioriza cartas com Poder 6+ para ativar Intimidate, Beat Chest e pivot ofensivo.
"""

from functools import lru_cache
from typing import Optional, List, Tuple, Dict, Any, Set, Union,  Set, Optional
from .base import HeroStrategy, TurnPlan, DANGEROUS_ON_HITS


class BruteStrategy(HeroStrategy):
    """
    Estratégia especializada para a classe Brute.
    Foco em manter cartas de poder 6+ na mão para pivot, descarte de habilidades
    e intimidar a mão do oponente.
    """
    is_heavy_hero: bool = True
    intellect: int = 4

    def get_intellect(self, state: Optional[dict] = None) -> int:
        """Retorna o Intelecto do herói Brute (CR 4.3.2), padrão 4 (Levia/Rhinar)."""
        if state and ("playerIntellect" in state or "intellect" in state):
            return int(state.get("playerIntellect", state.get("intellect", self.intellect)))
        return self.intellect

    def has_heavy_attack(self, card_info: dict) -> bool:
        return int(card_info.get("power", 0)) >= 6

    @lru_cache(maxsize=1024)
    def evaluate_attack_card(self, card_name: str, power: int, cost: int, has_go_again: bool, pitch: int) -> float:
        score = float(power)
        c_low = card_name.lower()
        if power >= 6:
            score += 6.0
        if any(w in c_low for w in ["intimidate", "bloodrush", "beat_chest", "pummel", "swing_big", "pack_hunt", "scabskin", "wreck_havoc"]):
            score += 5.0
        if has_go_again:
            score += 4.0
        score -= cost * 0.4
        return score

    @lru_cache(maxsize=1024)
    def evaluate_pitch_card(self, card_name: str, pitch: int, cost: int, power: int, has_go_again: bool) -> float:
        score = float(pitch) * 4.5
        if power >= 6:
            score -= 3.0
        if pitch == 3:
            score += 4.0
        return score

    @lru_cache(maxsize=1024)
    def evaluate_block_card(self, card_name: str, block_val: int, pitch: int, power: int, has_go_again: bool, **kwargs) -> float:
        if block_val <= 0:
            return -999.0
        # Bloquear com cartas de poder 6+ também abastece o cemitério para banir Blood Debt da Levia;
        # aplicar penalidade suave apenas em vermelhas 6+ (nunca -40/-25 que causa recusa total de bloqueio).
        base = float(block_val) * 2.5 - (power * 0.25)
        if power >= 6 and pitch == 1:
            base -= 3.0
        return base

    def evaluate_weapon_attack(self, card_name: str, floating_res: int, total_res: int, has_hand_attacks: bool) -> float:
        score = 4.0 + (2.0 if floating_res >= 1 else 0.0)
        if not has_hand_attacks:
            score += 3.5
        return score

    def analyze_turn_plan(self, state: dict) -> TurnPlan:
        my_hp = int(state.get("playerHealth", 20))
        hand = state.get("playerHand", [])
        arsenal = state.get("playerArsenal", [])
        all_cards = list(hand) + list(arsenal)
        active_chain = state.get("activeChainLink") or {}
        opp_power = int(active_chain.get("totalPower", state.get("combatChainPower", 0)))
        incoming_name = str(active_chain.get("cardNumber", "")).lower()

        if state.get("amIBloodDebtImmune"):
            blood_debt_count = 0
        elif state.get("myBloodDebtCount") is not None:
            blood_debt_count = int(state.get("myBloodDebtCount") or 0)
        else:
            player_banish = state.get("playerBanish", [])
            blood_debt_count = sum(
                1 for b in player_banish
                if isinstance(b, dict) and (
                    "blood debt" in str(b.get("keywords", [])).lower()
                    or "blood debt" in str(b.get("text", "")).lower()
                    or any(k in str(b.get("cardNumber", "")).lower() for k in ["bloodrush", "dreadbore", "shadow", "graven", "howl", "hungering", "convulsion", "unhallowed"])
                )
            )

        is_fatal = (my_hp - opp_power - blood_debt_count) <= 0
        has_dangerous_on_hit = any(oh in incoming_name for oh in DANGEROUS_ON_HITS)

        floating_res = int(state.get("playerPitchCount", 0))
        if floating_res == 0:
            resources = state.get("playerResources", [0, 0])
            floating_res = int(resources[0]) if isinstance(resources, list) and resources else 0

        opp_hand_count = int(state.get("opponentHandCount", state.get("theirHandCount", 0)))
        has_go_again = bool(
            active_chain.get("goAgain")
            or active_chain.get("hasGoAgain")
            or "go again" in str(active_chain.get("keywords", [])).lower().replace("_", " ")
        )

        if self.should_trigger_survival_block(
            my_hp, opp_power, is_fatal, has_dangerous_on_hit, hand, floating_res,
            has_go_again=has_go_again, opp_hand_count=opp_hand_count,
        ):
            return TurnPlan(
                plan_type="SURVIVAL_BLOCK",
                can_absorb_damage=False,
                max_block_cards=len(hand),
                reason="Brute survival mode: blocking incoming lethal or critical damage"
            )

        # 2. MODO LEVIA: PREVENÇÃO DE BLOOD DEBT (CR 8.5.8)
        # Se houver cartas com Blood Debt na banished zone, atacamos com 6+ de poder
        # para ativar a habilidade da Levia e desligar a perda de vida na End Phase!
        if blood_debt_count > 0 and not is_fatal:
            smash_card = None
            for c in all_cards:
                power = int(c.get("power", 0))
                if power >= 6 or self.has_heavy_attack(c):
                    smash_card = c
                    break
            if smash_card is not None:
                cost = int(smash_card.get("cost", 0))
                needed_pitch = max(0, cost - floating_res)
                pitch_card = None
                for c in hand:
                    if c is smash_card:
                        continue
                    if int(c.get("pitch", 1)) >= needed_pitch:
                        pitch_card = c
                        break
                if needed_pitch == 0 or pitch_card is not None:
                    s_name = str(smash_card.get("cardNumber") or smash_card.get("name", ""))
                    reserved: Set[str] = {s_name}
                    if pitch_card is not None:
                        reserved.add(str(pitch_card.get("cardNumber") or pitch_card.get("name", "")))
                    reserved_in_hand = [c for c in hand if str(c.get("cardNumber") or c.get("name", "")) in reserved]
                    max_blocks = max(0, len(hand) - len(reserved_in_hand))
                    return TurnPlan(
                        plan_type="LEVIA_BLOOD_DEBT_PREVENTION",
                        reserved_card_names=reserved,
                        can_absorb_damage=(my_hp > max(12, blood_debt_count * 3) and opp_power <= 6 and not has_dangerous_on_hit),
                        max_block_cards=max_blocks,
                        offensive_potential=float(smash_card.get("power", 6)),
                        reason=f"Levia Blood Debt Prevention: reserving {s_name} (6+ power) to banish and disable {blood_debt_count} Blood Debt damage"
                    )

        # 3. PIVOT_BRUTE_SMASH: Ataque de poder 6+ com pitch disponível
        if my_hp >= 10 and not has_dangerous_on_hit:
            smash_card = None
            for c in all_cards:
                power = int(c.get("power", 0))
                if power >= 6 or self.has_heavy_attack(c):
                    smash_card = c
                    break

            if smash_card is not None:
                cost = int(smash_card.get("cost", 0))
                needed_pitch = max(0, cost - floating_res)
                pitch_card = None
                for c in hand:
                    if c is smash_card:
                        continue
                    if int(c.get("pitch", 1)) >= needed_pitch:
                        pitch_card = c
                        break

                if needed_pitch == 0 or pitch_card is not None:
                    s_name = str(smash_card.get("cardNumber") or smash_card.get("name", ""))
                    reserved: Set[str] = {s_name}
                    if pitch_card is not None:
                        reserved.add(str(pitch_card.get("cardNumber") or pitch_card.get("name", "")))

                    reserved_in_hand = [c for c in hand if str(c.get("cardNumber") or c.get("name", "")) in reserved]
                    max_blocks = max(0, len(hand) - len(reserved_in_hand))
                    return TurnPlan(
                        plan_type="PIVOT_BRUTE_SMASH",
                        reserved_card_names=reserved,
                        can_absorb_damage=(my_hp >= 18 and opp_power <= 5),
                        max_block_cards=max_blocks,
                        offensive_potential=float(smash_card.get("power", 6)),
                        reason=f"Brute pivot smash: holding 6+ power attack {s_name} and pitch for aggressive turn"
                    )

        return super().analyze_turn_plan(state)
