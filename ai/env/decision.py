"""
ai/env/decision.py
==================
Interface Única de Decisão (Observation, Action, Decision) inspirada em RLCard/DouZero
e OpenSpiel InformationState.

Resolve na raiz:
  - A divergência Sim2Real (Talishar mode=27) vs Headless (mode=0..7);
  - O bug de máscara derivada de política one-hot (B1);
  - A inferência frágil de slot por uniqueID (B2);
  - A codificação do herói por hash escalar (B3 — heróis agora são tokens de carta);
  - A divergência de geradores de ações legais (B5).
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple
import numpy as np

# ── Tipos de Ação (ActionKind) ──────────────────────────────────────────────
ACT_PLAY_ATTACK = 0      # Jogar ataque / ação da mão, arsenal, banish ou cemitério
ACT_ACTIVATE_EQUIP = 1   # Ativar arma, equipamento ou habilidade de herói
ACT_PITCH = 2            # Dar pitch em carta da mão (Fase P)
ACT_BLOCK = 3            # Declarar bloqueio com carta da mão ou equipamento (Fase B)
ACT_REACTION = 4         # Jogar Attack Reaction, Defense Reaction ou Instant (Fase A/D/I)
ACT_ARSENAL = 5          # Colocar carta da mão no Arsenal (Fase ARS)
ACT_MODAL_CHOICE = 6     # Seleção de alvo / modal (CHOOSEMULTIZONE / BUTTONINPUT)
ACT_CANCEL = 7           # Cancelar jogada impagável (mode 10000)
ACT_PASS = 8             # Passar prioridade / encerrar fase / absorver dano (mode 99/31)

# ── Zonas dos Tokens (TokenZone) ────────────────────────────────────────────
ZONE_PAD = 0
ZONE_HERO = 1
ZONE_HAND = 2
ZONE_EQUIP = 3
ZONE_WEAPON = 4
ZONE_ARSENAL = 5
ZONE_ACTIVE_CHAIN = 6
ZONE_ARENA_ITEM_ALLY = 7
ZONE_GRAVE_TOP = 8
ZONE_BANISH_PLAYABLE = 9
ZONE_HISTORY_EVENT = 10

# ── Dono do Token (TokenOwner) ──────────────────────────────────────────────
OWNER_PAD = 0
OWNER_SELF = 1
OWNER_OPP = 2

MAX_OBS_TOKENS = 32      # 2 Heróis + 8 Mão + 4 Equip + 2 Armas + 2 Arsenal + 2 Chain/Arena + 4 Banish/Grave + 8 Eventos
MAX_LEGAL_ACTIONS = 32   # Até 32 ações legais enumeradas por decisão
ACTION_FEAT_DIM = 8      # [kind_norm, cost_norm, power_norm, block_norm, pitch_norm, has_ga, is_eq_or_ars, teacher_norm]


@dataclass(slots=True)
class Observation:
    """
    Representação compacta e estruturada do Information State para a Rede Neural Pointer v3.
    Inclui tokens de cartas (com heróis próprio e oponente e histórico público) e o vetor global de 64 dims.
    """
    global_vec: np.ndarray        # float32 (64,)
    token_card_ids: np.ndarray    # int16 (MAX_OBS_TOKENS,) — índice em data/card_embeddings.pt (0 = PAD)
    token_zones: np.ndarray       # int8 (MAX_OBS_TOKENS,) — ZONE_*
    token_owners: np.ndarray      # int8 (MAX_OBS_TOKENS,) — OWNER_*
    token_scalars: np.ndarray     # float32 (MAX_OBS_TOKENS, 4) — [power_norm, def_norm, cost_or_pitch_norm, flags]
    flat_state_vec: np.ndarray    # float32 (832,) — compatibilidade com backbone e testes legados
    slot_lookup: Dict[Tuple[int, int], int] = field(default_factory=dict)  # (zone, local_idx) -> token_idx

    def cache_key(self) -> bytes:
        """
        Chave binária determinística da entrada da rede (padrão OpenSpiel alpha_zero/evaluator.py).
        Independe das cartas ocultas sorteadas na mão do oponente, garantindo cache hit entre mundos!
        """
        return (
            self.token_card_ids.tobytes()
            + self.token_zones.tobytes()
            + self.token_owners.tobytes()
            + np.round(self.global_vec, 3).tobytes()
        )


@dataclass(slots=True)
class Action:
    """Ação legal candidata apontando diretamente para o token-fonte (`token_idx`) na Observation."""
    kind: int                     # ACT_*
    token_idx: int                # Índice [0..MAX_OBS_TOKENS-1] na Observation (-1 para PASS/CANCEL/MODAL sem carta)
    name: str                     # Nome legível da carta/ação
    features: np.ndarray          # float32 (ACTION_FEAT_DIM,)
    teacher_score: float = 0.0    # Score tático do Professor (HeroStrategy / Pruner)
    payload: Dict[str, Any] = field(default_factory=dict)  # Payload bruto para Talishar / GameSimulator


@dataclass(slots=True)
class Decision:
    """Envelope unificado de decisão emitido em qualquer fase (M, B, P, D, ARS) no Talishar ou Headless."""
    obs: Observation
    legal_actions: List[Action]
    player_id: int = 1
    phase: str = "M"
    turn_num: int = 1

    def teacher_policy_distribution(self, temperature: float = 2.5) -> np.ndarray:
        """Converte os teacher_scores das K ações legais em uma distribuição de probabilidade suave Δ^K."""
        k = len(self.legal_actions)
        if k == 0:
            return np.zeros(0, dtype=np.float32)
        scores = np.array([float(a.teacher_score) for a in self.legal_actions], dtype=np.float32)
        if float(np.ptp(scores)) < 1e-6:
            return np.zeros(k, dtype=np.float32)
        temp = max(0.25, float(temperature))
        logits = (scores - scores.max()) / temp
        exp_l = np.exp(logits)
        return (exp_l / max(1e-9, float(exp_l.sum()))).astype(np.float32)

    def pack_action_tensors(self, max_k: int = MAX_LEGAL_ACTIONS) -> Tuple[np.ndarray, np.ndarray, np.ndarray, int]:
        """Empacota as ações legais em arrays de tamanho fixo max_k para o ReplayBuffer e batch inference."""
        kinds = np.full(max_k, ACT_PASS, dtype=np.int8)
        token_idxs = np.full(max_k, -1, dtype=np.int16)
        feats = np.zeros((max_k, ACTION_FEAT_DIM), dtype=np.float32)
        k = min(len(self.legal_actions), max_k)
        for i in range(k):
            act = self.legal_actions[i]
            kinds[i] = int(act.kind)
            token_idxs[i] = int(act.token_idx)
            feats[i] = np.asarray(act.features, dtype=np.float32)[:ACTION_FEAT_DIM]
        return kinds, token_idxs, feats, k


def _resolve_card_embedding_idx(card_or_name: Any, c2idx: Mapping[str, int]) -> Tuple[int, str]:
    """Resolve um objeto de carta ou slug para o índice na tabela data/card_embeddings.pt."""
    c_id = ""
    if isinstance(card_or_name, Mapping):
        c_id = str(card_or_name.get("cardNumber") or card_or_name.get("name") or "").lower().strip()
    elif isinstance(card_or_name, str):
        c_id = card_or_name.lower().strip()
    if not c_id:
        return 0, ""
    idx = c2idx.get(c_id, 0)
    if idx == 0:
        norm_id = c_id.replace(" ", "_").replace("-", "_")
        idx = c2idx.get(norm_id, 0)
    return int(idx), c_id


def _card_scalar_tuple(card_or_name: Any) -> Tuple[float, float, float, float]:
    """Extrai (power_norm, def_norm, cost_or_pitch_norm, status_flag) de uma carta em O(1)."""
    from ai.game_simulator import GameSimulator
    if isinstance(card_or_name, Mapping):
        meta = GameSimulator.extract_card_meta(card_or_name)
        pwr = float(next((v for v in (card_or_name.get("power"), card_or_name.get("attackPower"), card_or_name.get("powerValue"), meta.get("power")) if v is not None and v != ""), 0) or 0)
        dfn = float(next((v for v in (card_or_name.get("defense"), card_or_name.get("block"), card_or_name.get("blockValue"), meta.get("defense")) if v is not None and v != ""), 0) or 0)
        cst = float(card_or_name.get("cost", meta.get("cost", 0)) or 0)
        ptc = float(card_or_name.get("pitch", meta.get("pitch", 0)) or 0)
        ga = 1.0 if bool(card_or_name.get("has_go_again", meta.get("has_go_again", False))) else 0.0
    else:
        meta = GameSimulator.extract_card_meta(card_or_name)
        pwr = float(meta.get("power", 0) or 0)
        dfn = float(meta.get("defense", 0) or 0)
        cst = float(meta.get("cost", 0) or 0)
        ptc = float(meta.get("pitch", 0) or 0)
        ga = 1.0 if bool(meta.get("has_go_again", False)) else 0.0
    return (
        min(pwr / 15.0, 1.0),
        min(dfn / 10.0, 1.0),
        min((cst + ptc * 0.25) / 6.0, 1.0),
        ga,
    )


def build_observation(state: Mapping[str, Any], player_id: int = 1) -> Observation:
    """
    Constrói a Observation completa a partir de qualquer estado (Talishar ou Headless/ImmutableGameState).
    Layout canônico dos 32 tokens:
      - Token 0     : Herói do Jogador (ZONE_HERO, OWNER_SELF)
      - Token 1     : Herói do Oponente (ZONE_HERO, OWNER_OPP)
      - Tokens 2..9 : Mão do Jogador (até 8 cartas, ZONE_HAND, OWNER_SELF)
      - Tokens 10..13: Equipamentos do Jogador (até 4 peças, ZONE_EQUIP, OWNER_SELF)
      - Tokens 14..15: Armas do Jogador (até 2 armas, ZONE_WEAPON, OWNER_SELF)
      - Tokens 16..17: Arsenal do Jogador (até 2 cartas, ZONE_ARSENAL, OWNER_SELF)
      - Token 18    : Active Chain Link (ZONE_ACTIVE_CHAIN)
      - Token 19    : Principal Item/Aliado na Arena (ZONE_ARENA_ITEM_ALLY)
      - Tokens 20..21: Cartas jogáveis no Banish / Topo do Cemitério Próprio
      - Tokens 22..23: Equipamento / Arma primária do Oponente + Topo do Cemitério Rival
      - Tokens 24..31: Histórico Público Recente (action_record / pitch & discard recentes)
    """
    from ai.model import FaBCardTransformerNetwork, _get_card_embeddings_table

    flat_vec = FaBCardTransformerNetwork.extract_state_vector(dict(state) if not isinstance(state, dict) else state, player_id=player_id)
    global_vec = flat_vec[:64].copy()

    _, c2idx = _get_card_embeddings_table()
    token_card_ids = np.zeros(MAX_OBS_TOKENS, dtype=np.int16)
    token_zones = np.zeros(MAX_OBS_TOKENS, dtype=np.int8)
    token_owners = np.zeros(MAX_OBS_TOKENS, dtype=np.int8)
    token_scalars = np.zeros((MAX_OBS_TOKENS, 4), dtype=np.float32)
    slot_lookup: Dict[Tuple[int, int], int] = {}

    def _set_token(t_idx: int, card_obj: Any, zone: int, owner: int, local_idx: int = -1) -> None:
        if not (0 <= t_idx < MAX_OBS_TOKENS) or card_obj is None:
            return
        c_idx, c_slug = _resolve_card_embedding_idx(card_obj, c2idx)
        # Mesmo que o slug não esteja no vocabulário (c_idx == 0), preserva um ID base > 0 se houver nome
        if c_idx == 0 and c_slug:
            c_idx = (sum(ord(ch) for ch in c_slug) % max(1, len(c2idx) - 1)) + 1
        token_card_ids[t_idx] = int(c_idx)
        token_zones[t_idx] = int(zone)
        token_owners[t_idx] = int(owner)
        token_scalars[t_idx] = _card_scalar_tuple(card_obj)
        if local_idx >= 0 and owner == OWNER_SELF:
            slot_lookup[(zone, local_idx)] = t_idx

    # Particiona playerEquipment / opponentEquipment do Talishar PHP (pode misturar Herói type="C", Armas type="W"/Off-Hand e Armaduras)
    equip = state.get("playerEquipment") or ()
    eq_hero = None
    eq_weapons: List[Any] = []
    eq_armor: List[Any] = []
    if isinstance(equip, (list, tuple)):
        for eq in equip:
            if isinstance(eq, Mapping) and str(eq.get("type", "")).upper() == "C":
                if eq_hero is None:
                    eq_hero = eq
            elif isinstance(eq, Mapping) and (
                str(eq.get("type", "")).upper() in ("W", "WEAPON")
                or "weapon" in str(eq.get("slot", eq.get("type", ""))).lower()
                or str(eq.get("sType", "")).lower() == "off-hand"
            ):
                eq_weapons.append(eq)
            else:
                eq_armor.append(eq)

    o_equip = list(state.get("opponentEquipment") or state.get("theirEquipment") or ())
    o_eq_hero = o_equip[0] if (o_equip and isinstance(o_equip[0], Mapping) and str(o_equip[0].get("type", "")).upper() == "C") else None

    # 0 & 1: Heróis (Próprio e Oponente) — Resolve Bug B3!
    p_hero = state.get("playerHero") or state.get("character") or eq_hero or "generic_hero"
    o_hero = state.get("opponentHero") or state.get("theirCharacter") or o_eq_hero or "generic_hero"
    _set_token(0, p_hero, ZONE_HERO, OWNER_SELF, 0)
    _set_token(1, o_hero, ZONE_HERO, OWNER_OPP, 0)

    # 2..9: Mão do Jogador (até 8 cartas)
    hand = state.get("playerHand") or ()
    if isinstance(hand, (list, tuple)):
        for i, c in enumerate(hand[:8]):
            _set_token(2 + i, c, ZONE_HAND, OWNER_SELF, i)

    # 10..13: Equipamentos/Armaduras do Jogador (até 4 peças reais, sem truncar por Herói/Armas)
    for i, eq in enumerate(eq_armor[:4]):
        _set_token(10 + i, eq, ZONE_EQUIP, OWNER_SELF, i)

    # 14..15: Armas do Jogador (até 2 armas)
    weapons = state.get("playerWeapons") or ()
    w_list = list(weapons) if (isinstance(weapons, (list, tuple)) and weapons) else eq_weapons
    for i, wep in enumerate(w_list[:2]):
        _set_token(14 + i, wep, ZONE_WEAPON, OWNER_SELF, i)

    # 16..17: Arsenal do Jogador (até 2 cartas)
    arsenal = state.get("playerArsenal") or state.get("playerArse") or ()
    if isinstance(arsenal, (list, tuple)):
        for i, ars in enumerate(arsenal[:2]):
            _set_token(16 + i, ars, ZONE_ARSENAL, OWNER_SELF, i)

    # 18: Active Chain Link
    active_chain = state.get("activeChainLink") or {}
    if isinstance(active_chain, Mapping) and (active_chain.get("cardNumber") or active_chain.get("name")):
        _set_token(18, active_chain, ZONE_ACTIVE_CHAIN, OWNER_SELF, 0)

    # 19: Arena Item / Ally
    opp_items = list(state.get("opponentItems") or state.get("theirItems") or ())
    p_allies = list(state.get("playerAllies") or ())
    if p_allies:
        _set_token(19, p_allies[0], ZONE_ARENA_ITEM_ALLY, OWNER_SELF, 0)
    elif opp_items:
        _set_token(19, opp_items[0], ZONE_ARENA_ITEM_ALLY, OWNER_OPP, 0)

    # 20..21: Banish / Graveyard do Jogador
    p_banish = list(state.get("playerBanish") or ())
    p_grave = list(state.get("playerDiscard") or state.get("playerGraveyard") or ())
    if p_banish:
        _set_token(20, p_banish[-1], ZONE_BANISH_PLAYABLE, OWNER_SELF, 0)
    if p_grave:
        _set_token(21, p_grave[-1], ZONE_GRAVE_TOP, OWNER_SELF, 0)

    # 22..23: Equipamento/Arma e Cemitério do Oponente
    o_grave = list(state.get("opponentDiscard") or state.get("theirDiscard") or ())
    o_non_hero = [e for e in o_equip if e is not o_eq_hero]
    if o_non_hero:
        _set_token(22, o_non_hero[0], ZONE_EQUIP, OWNER_OPP, 0)
    elif o_equip:
        _set_token(22, o_equip[0], ZONE_EQUIP, OWNER_OPP, 0)
    if o_grave:
        _set_token(23, o_grave[-1], ZONE_GRAVE_TOP, OWNER_OPP, 0)

    # 24..31: Histórico Público Recente (action_record / últimos pitches e descartes)
    history_events = list(state.get("actionHistory") or state.get("publicEventLog") or ())
    if not history_events:
        # Constrói histórico público recente a partir das últimas cartas vistas no pitch e discard de ambos
        p_pitch = list(state.get("playerPitch") or ())
        o_pitch = list(state.get("opponentPitch") or state.get("theirPitch") or ())
        for c in p_pitch[-2:]:
            history_events.append((c, OWNER_SELF))
        for c in o_pitch[-3:]:
            history_events.append((c, OWNER_OPP))
        for c in o_grave[-3:]:
            history_events.append((c, OWNER_OPP))

    for h_i, ev in enumerate(history_events[-8:]):
        if isinstance(ev, tuple) and len(ev) == 2:
            c_ev, ow = ev
        elif isinstance(ev, Mapping):
            c_ev = ev
            ow = OWNER_OPP if ev.get("owner") == "opp" else OWNER_SELF
        else:
            c_ev, ow = ev, OWNER_SELF
        _set_token(24 + h_i, c_ev, ZONE_HISTORY_EVENT, ow, h_i)

    return Observation(
        global_vec=global_vec,
        token_card_ids=token_card_ids,
        token_zones=token_zones,
        token_owners=token_owners,
        token_scalars=token_scalars,
        flat_state_vec=flat_vec,
        slot_lookup=slot_lookup,
    )


def make_action_features(
    kind: int,
    cost: float = 0.0,
    power: float = 0.0,
    block: float = 0.0,
    pitch: float = 0.0,
    has_go_again: bool = False,
    is_eq_or_ars: bool = False,
    teacher_score: float = 0.0,
) -> np.ndarray:
    """Constrói o vetor de features da ação candidata (ACTION_FEAT_DIM = 8)."""
    return np.array([
        float(kind) / 8.0,
        min(max(0.0, float(cost)) / 6.0, 1.0),
        min(max(0.0, float(power)) / 15.0, 1.0),
        min(max(0.0, float(block)) / 10.0, 1.0),
        min(max(0.0, float(pitch)) / 3.0, 1.0),
        1.0 if has_go_again else 0.0,
        1.0 if is_eq_or_ars else 0.0,
        0.0,
    ], dtype=np.float32)


def candidate_dict_to_action(cand: Mapping[str, Any], obs: Observation, default_kind: int = ACT_PLAY_ATTACK) -> Action:
    """
    Converte um dicionário candidato emitido pelos pruners CR ou pelo simulador em um Action tipado
    com ponteiro exato (`token_idx`) para a Observation.
    """
    raw_type = str(cand.get("type", "")).lower()
    mode = int(cand.get("mode", 99) or 99)
    name = str(cand.get("name") or cand.get("cardNumber") or raw_type or "action")
    t_score = float(cand.get("score", 0.0) or 0.0)
    cost = float(cand.get("cost", 0.0) or 0.0)
    power = float(cand.get("power", cand.get("attackPower", 0.0)) or 0.0)
    block = float(cand.get("block", cand.get("defense", 0.0)) or 0.0)
    pitch = float(cand.get("pitch", 0.0) or 0.0)
    has_ga = bool(cand.get("has_go_again", False))

    if raw_type in ("pass", "pass_priority", "pass_block", "no_block", "pass_arsenal") or mode in (99, 100, 101, 31):
        kind = ACT_PASS
        token_idx = -1
        is_eq_ars = False
    elif raw_type in ("cancel", "undo") or mode == 10000:
        kind = ACT_CANCEL
        token_idx = -1
        is_eq_ars = False
    elif raw_type == "pitch" or default_kind == ACT_PITCH:
        kind = ACT_PITCH
        slot_i = int(cand.get("slot_idx", cand.get("idx", cand.get("card_index", 0))) or 0)
        token_idx = obs.slot_lookup.get((ZONE_HAND, max(0, min(7, slot_i))), 2 + max(0, min(7, slot_i)))
        is_eq_ars = False
    elif raw_type in ("block", "defense_block") or default_kind == ACT_BLOCK or mode == 28:
        kind = ACT_BLOCK
        slot_i = int(cand.get("slot_idx", cand.get("idx", cand.get("card_index", 0))) or 0)
        if bool(cand.get("is_equipment")):
            token_idx = obs.slot_lookup.get((ZONE_EQUIP, max(0, min(3, slot_i))), 10 + max(0, min(3, slot_i)))
            is_eq_ars = True
        elif bool(cand.get("is_arsenal")):
            token_idx = obs.slot_lookup.get((ZONE_ARSENAL, max(0, min(1, slot_i))), 16 + max(0, min(1, slot_i)))
            is_eq_ars = True
        else:
            token_idx = obs.slot_lookup.get((ZONE_HAND, max(0, min(7, slot_i))), 2 + max(0, min(7, slot_i)))
            is_eq_ars = False
    elif raw_type == "arsenal" or default_kind == ACT_ARSENAL or mode == 4:
        kind = ACT_ARSENAL
        slot_i = int(cand.get("slot_idx", cand.get("idx", cand.get("card_index", 0))) or 0)
        token_idx = obs.slot_lookup.get((ZONE_HAND, max(0, min(7, slot_i))), 2 + max(0, min(7, slot_i)))
        is_eq_ars = True
    elif raw_type in ("weapon", "weapon_attack", "weapon_buff") or mode in (16, 17):
        kind = ACT_ACTIVATE_EQUIP
        slot_i = int(cand.get("slot_idx", cand.get("idx", 0)) or 0)
        token_idx = obs.slot_lookup.get((ZONE_WEAPON, max(0, min(1, slot_i))), 14 + max(0, min(1, slot_i)))
        is_eq_ars = True
    elif raw_type == "hero_ability":
        kind = ACT_ACTIVATE_EQUIP
        token_idx = 0  # Token 0 é sempre o Herói do Jogador
        is_eq_ars = True
    elif raw_type in ("equipment", "equipment_ability") or mode == 3 or bool(cand.get("is_equipment")):
        kind = ACT_ACTIVATE_EQUIP
        slot_i = int(cand.get("slot_idx", cand.get("idx", 0)) or 0)
        token_idx = obs.slot_lookup.get((ZONE_EQUIP, max(0, min(3, slot_i))), 10 + max(0, min(3, slot_i)))
        is_eq_ars = True
    elif "arsenal" in raw_type or mode == 5:
        kind = ACT_REACTION if default_kind == ACT_REACTION else ACT_PLAY_ATTACK
        slot_i = int(cand.get("slot_idx", cand.get("idx", 0)) or 0)
        token_idx = obs.slot_lookup.get((ZONE_ARSENAL, max(0, min(1, slot_i))), 16 + max(0, min(1, slot_i)))
        is_eq_ars = True
    elif "banish" in raw_type:
        kind = ACT_PLAY_ATTACK
        token_idx = 20
        is_eq_ars = False
    elif "grave" in raw_type or "discard" in raw_type:
        kind = ACT_PLAY_ATTACK
        token_idx = 21
        is_eq_ars = False
    elif "ally" in raw_type or "item" in raw_type:
        kind = ACT_PLAY_ATTACK
        token_idx = 19
        is_eq_ars = False
    elif default_kind == ACT_MODAL_CHOICE:
        kind = ACT_MODAL_CHOICE
        token_idx = -1
        is_eq_ars = False
    else:
        kind = default_kind
        slot_i = int(cand.get("slot_idx", cand.get("idx", cand.get("card_index", 0))) or 0)
        token_idx = obs.slot_lookup.get((ZONE_HAND, max(0, min(7, slot_i))), 2 + max(0, min(7, slot_i)))
        is_eq_ars = False

    feats = make_action_features(
        kind=kind,
        cost=cost,
        power=power,
        block=block,
        pitch=pitch,
        has_go_again=has_ga,
        is_eq_or_ars=is_eq_ars,
        teacher_score=t_score,
    )
    return Action(
        kind=kind,
        token_idx=token_idx,
        name=name,
        features=feats,
        teacher_score=t_score,
        payload=dict(cand),
    )


def build_decision(
    state: Mapping[str, Any],
    candidates: Optional[Sequence[Mapping[str, Any]]] = None,
    phase: Optional[str] = None,
    player_id: int = 1,
    include_pass: bool = True,
) -> Decision:
    """
    Constrói o objeto Decision unificado contendo a Observation (tokens + global_vec)
    e a lista de Action legais enumeradas.
    """
    raw_tp = state.get("turnPhase", state.get("phase", "M"))
    if isinstance(raw_tp, Mapping):
        raw_tp = raw_tp.get("turnPhase", "M")
    ph = str(phase or raw_tp or "M").upper()
    turn_num = int(state.get("turnNo", state.get("currentTurn", state.get("turn", 1))) or 1)

    obs = build_observation(state, player_id=player_id)

    default_kind = ACT_PLAY_ATTACK
    if ph in ("B", "BLOCK", "DEFENSE"):
        default_kind = ACT_BLOCK
    elif ph in ("P", "PITCH", "PDECK"):
        default_kind = ACT_PITCH
    elif ph in ("A", "D", "INSTANT", "REACTION"):
        default_kind = ACT_REACTION
    elif ph == "ARS":
        default_kind = ACT_ARSENAL
    elif ph in (
        "CHOOSEARCANE", "OPT", "BUTTONINPUT", "CHOOSECARD", "MAYCHOOSECARD",
        "CHOOSEMULTIZONE", "MAYCHOOSEMULTIZONE", "YESNO", "DOCRANK",
        "CHOOSEHAND", "MAYCHOOSEHAND", "CHOOSETOP", "CHOOSEBOTTOM", "HANDTOPBOTTOM",
    ):
        default_kind = ACT_MODAL_CHOICE

    if candidates is None:
        from ai.game_simulator import GameSimulator
        candidates = GameSimulator.get_fast_legal_actions(state)

    legal_actions: List[Action] = []
    has_pass = False
    for cand in candidates[:MAX_LEGAL_ACTIONS]:
        act = candidate_dict_to_action(cand, obs, default_kind=default_kind)
        if act.kind == ACT_PASS:
            has_pass = True
        legal_actions.append(act)

    if include_pass and not has_pass and len(legal_actions) < MAX_LEGAL_ACTIONS and ph not in ("P", "PDECK"):
        legal_actions.append(
            Action(
                kind=ACT_PASS,
                token_idx=-1,
                name="pass_priority",
                features=make_action_features(kind=ACT_PASS, teacher_score=0.0),
                teacher_score=0.0,
                payload={"type": "pass_priority", "name": "pass_priority", "mode": 99},
            )
        )

    if not legal_actions:
        legal_actions.append(
            Action(
                kind=ACT_PASS,
                token_idx=-1,
                name="pass_priority",
                features=make_action_features(kind=ACT_PASS, teacher_score=0.0),
                teacher_score=0.0,
                payload={"type": "pass_priority", "name": "pass_priority", "mode": 99},
            )
        )

    return Decision(
        obs=obs,
        legal_actions=legal_actions,
        player_id=player_id,
        phase=ph,
        turn_num=turn_num,
    )
