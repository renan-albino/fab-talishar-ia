"""
ai/model.py
===========
FaBCardTransformerNetwork: Rede Neural com Atenção Carta-a-Carta e Contexto Global (v2).
Substitui o antigo MLP estático por uma arquitetura moderna baseada em Card Embeddings
tensoriais em O(1), Transformer Encoder e Cross-Attention contextual.
"""

import os
import json
import shutil
import logging
import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np
from typing import Tuple, Dict, Any, List, Optional

STATE_DIM = 832
ACTION_DIM = 32
CARD_EMBEDDING_DIM = 48
NUM_CARD_SLOTS = 16

from collections.abc import Mapping

# ══════════════════════════════════════════════════════════════════
# CARREGAMENTO EM MEMÓRIA DA MATRIZ DE EMBEDDINGS (CACHED O(1))
# ══════════════════════════════════════════════════════════════════

_CARD_EMBEDDINGS_TABLE: Optional[torch.Tensor] = None
_CARD_EMBEDDINGS_BY_DEVICE: Dict[torch.device, torch.Tensor] = {}
_CARD_EMBEDDINGS_NP: Optional[np.ndarray] = None
_CARD_EMBEDDINGS_LAST_TENSOR: Optional[Any] = None
_CARD_TO_IDX: Optional[Dict[str, int]] = None
_PHASES_TUPLE = ("M", "B", "A", "D", "P", "PDECK", "ARS", "STARTTURN", "INSTANT", "RESOLUTIONSTEP")


def _get_card_embeddings_table() -> Tuple[torch.Tensor, Dict[str, int]]:
    global _CARD_EMBEDDINGS_TABLE, _CARD_TO_IDX
    if _CARD_EMBEDDINGS_TABLE is None or _CARD_TO_IDX is None:
        try:
            from config.settings import DATA_DIR
            pt_path = DATA_DIR / "card_embeddings.pt"
            idx_path = DATA_DIR / "card_to_idx.json"

            if pt_path.exists() and idx_path.exists():
                _CARD_EMBEDDINGS_TABLE = torch.load(pt_path, map_location="cpu", weights_only=True)
                with open(idx_path, "r", encoding="utf-8") as f:
                    _CARD_TO_IDX = json.load(f)
            else:
                raise FileNotFoundError("Embeddings not found")
        except Exception as e:
            print(f"[Model] ⚠ Erro ao carregar card_embeddings.pt: {e}. Criando matriz vazia.")
            _CARD_EMBEDDINGS_TABLE = torch.zeros(1, CARD_EMBEDDING_DIM, dtype=torch.float32)
            _CARD_TO_IDX = {"<PAD>": 0}

    return _CARD_EMBEDDINGS_TABLE, _CARD_TO_IDX


def _get_card_embeddings_for_device(dev: torch.device) -> torch.Tensor:
    table, _ = _get_card_embeddings_table()
    cached = _CARD_EMBEDDINGS_BY_DEVICE.get(dev)
    if cached is None or cached.shape != table.shape:
        cached = table.to(dev)
        _CARD_EMBEDDINGS_BY_DEVICE[dev] = cached
    return cached


# ══════════════════════════════════════════════════════════════════
# ARQUITETURA CARD TRANSFORMER (DUAL HEAD + KATA-GO AUXILIARY)
# ══════════════════════════════════════════════════════════════════

class FaBCardTransformerNetwork(nn.Module):
    """
    Rede Neural Dual-Head com Atenção Carta-a-Carta e Contexto Global.
    Utiliza Self-Attention para relações de sinergia entre cartas ativas e
    Cross-Attention para conectar o estado da partida às ações ótimas.
    """

    def __init__(
        self,
        state_dim: int = None,
        action_dim: int = None,
        hidden_dim: int = None,
        num_layers: int = None,
        num_heads: int = None,
        dropout: float = None,
    ):
        super().__init__()
        try:
            from config.settings import SETTINGS
            state_dim = state_dim or SETTINGS.state_dim
            action_dim = action_dim or SETTINGS.action_dim
            hidden_dim = hidden_dim or SETTINGS.hidden_dim
            dropout = dropout if dropout is not None else SETTINGS.dropout
            num_layers = num_layers or getattr(SETTINGS, "num_layers", 2)
        except Exception:
            state_dim = state_dim or STATE_DIM
            action_dim = action_dim or ACTION_DIM
            hidden_dim = hidden_dim or 256
            dropout = dropout if dropout is not None else 0.1
            num_layers = num_layers or 2

        num_heads = num_heads or 4

        # Garante que hidden_dim seja divisível pelo número de cabeças
        if hidden_dim % num_heads != 0:
            hidden_dim = (hidden_dim // num_heads) * num_heads

        self.state_dim = state_dim
        self.action_dim = action_dim
        self.hidden_dim = hidden_dim
        self.num_layers = num_layers
        self.num_heads = num_heads

        # 1. Projeção das Entradas
        self.global_proj = nn.Sequential(
            nn.Linear(64, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.LeakyReLU(0.1),
        )

        self.card_proj = nn.Sequential(
            nn.Linear(CARD_EMBEDDING_DIM, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.LeakyReLU(0.1),
        )

        # 2. Zone Embeddings (5 zonas):
        # 0: Mão (8 slots), 1: Equip (4 slots), 2: Arsenal (2 slots), 3: Cadeia (1 slot), 4: Arena (1 slot)
        self.zone_embedding = nn.Embedding(5, hidden_dim)
        slot_zones = [0] * 8 + [1] * 4 + [2] * 2 + [3] * 1 + [4] * 1
        self.register_buffer("slot_zones", torch.tensor(slot_zones, dtype=torch.long))

        # 3. Backbone de Self-Attention (Interação entre cartas)
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=hidden_dim,
            nhead=num_heads,
            dim_feedforward=hidden_dim * 4,
            dropout=dropout,
            activation="gelu",
            batch_first=True,
            norm_first=True,  # Pre-LN para convergência estável
        )
        self.transformer = nn.TransformerEncoder(encoder_layer, num_layers=num_layers, enable_nested_tensor=False)

        # 4. Cross-Attention Contextual (Global State consulta Cartas Ativas)
        self.cross_attn = nn.MultiheadAttention(
            embed_dim=hidden_dim,
            num_heads=num_heads,
            dropout=dropout,
            batch_first=True,
        )
        self.cross_norm = nn.LayerNorm(hidden_dim)

        # 5. Camada de Fusão
        self.fusion_fc = nn.Sequential(
            nn.Linear(hidden_dim * 2, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
        )

        # 6. Policy Head (32 ações)
        policy_mid = max(64, hidden_dim // 2)
        self.policy_head = nn.Sequential(
            nn.Linear(hidden_dim, policy_mid),
            nn.LayerNorm(policy_mid),
            nn.LeakyReLU(0.1),
            nn.Linear(policy_mid, action_dim),
        )

        # 7. Value Head ([-1.0, +1.0])
        self.value_dropout = nn.Dropout(p=dropout if dropout is not None else 0.15)
        value_mid = max(32, hidden_dim // 4)
        self.value_head = nn.Sequential(
            nn.Linear(hidden_dim, value_mid),
            nn.LayerNorm(value_mid),
            nn.LeakyReLU(0.1),
            nn.Linear(value_mid, 1),
            nn.Tanh(),
        )

        # 8. Auxiliary Heads (KataGo - Delta HP e Turn Damage)
        aux_mid = max(32, hidden_dim // 4)
        self.aux_delta_hp = nn.Sequential(
            nn.Linear(hidden_dim, aux_mid),
            nn.LeakyReLU(0.1),
            nn.Linear(aux_mid, 1),
            nn.Tanh(),
        )
        self.aux_turn_dmg = nn.Sequential(
            nn.Linear(hidden_dim, aux_mid),
            nn.LeakyReLU(0.1),
            nn.Linear(aux_mid, 1),
            nn.ReLU(),
        )

        # 9. Pointer Action-In-Input Architecture (padrão RLCard DMC / DouZero)
        self.owner_embedding = nn.Embedding(3, hidden_dim)
        self.ext_zone_embedding = nn.Embedding(12, hidden_dim)
        self.token_scalar_proj = nn.Linear(4, hidden_dim)
        self.action_kind_embedding = nn.Embedding(10, 32)
        self.special_token_embedding = nn.Embedding(10, hidden_dim)
        self.pointer_action_head = nn.Sequential(
            nn.Linear(hidden_dim * 2 + 32 + 8, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, 1),
        )

    def encode_observation_tokens(
        self,
        token_card_ids: torch.Tensor,
        token_zones: torch.Tensor,
        token_owners: torch.Tensor,
        token_scalars: torch.Tensor,
        global_vec: torch.Tensor,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Codifica os tokens estruturados da Observation (MAX_OBS_TOKENS=32) e o vetor global (64-dim).
        Retorna (encoded_tokens [B, T, H], fused [B, H]).
        """
        dev = self.slot_zones.device
        if token_card_ids.dim() == 1:
            token_card_ids = token_card_ids.unsqueeze(0)
            token_zones = token_zones.unsqueeze(0)
            token_owners = token_owners.unsqueeze(0)
            token_scalars = token_scalars.unsqueeze(0)
            global_vec = global_vec.unsqueeze(0)

        ids = token_card_ids.to(device=dev, dtype=torch.long)
        zones = token_zones.to(device=dev, dtype=torch.long).clamp(0, 11)
        owners = token_owners.to(device=dev, dtype=torch.long).clamp(0, 2)
        scalars = token_scalars.to(device=dev, dtype=torch.float32)
        g_vec = global_vec.to(device=dev, dtype=torch.float32)

        table = _get_card_embeddings_for_device(dev)
        ids_clamped = ids.clamp(0, max(0, table.shape[0] - 1))
        card_embs = table[ids_clamped]  # [B, T, 48]

        h_tokens = (
            self.card_proj(card_embs)
            + self.ext_zone_embedding(zones)
            + self.owner_embedding(owners)
            + self.token_scalar_proj(scalars)
        )

        valid_tokens = (ids > 0) | (zones > 0)
        padding_mask = ~valid_tokens
        all_pad = padding_mask.all(dim=-1)
        if all_pad.any():
            padding_mask = padding_mask.clone()
            padding_mask[:, 0] = padding_mask[:, 0] & ~all_pad

        encoded_tokens = self.transformer(h_tokens, src_key_padding_mask=padding_mask)
        h_global = self.global_proj(g_vec).unsqueeze(1)
        attn_out, _ = self.cross_attn(
            query=h_global,
            key=encoded_tokens,
            value=encoded_tokens,
            key_padding_mask=padding_mask,
        )
        h_context = self.cross_norm(h_global + attn_out).squeeze(1)
        mask_weights = valid_tokens.float().unsqueeze(-1)
        token_pool = (encoded_tokens * mask_weights).sum(dim=1) / mask_weights.sum(dim=1).clamp(min=1.0)
        fused = self.fusion_fc(torch.cat([h_context, token_pool], dim=-1))
        return encoded_tokens, fused

    def forward_pointer(
        self,
        token_card_ids: torch.Tensor,
        token_zones: torch.Tensor,
        token_owners: torch.Tensor,
        token_scalars: torch.Tensor,
        global_vec: torch.Tensor,
        act_kinds: torch.Tensor,
        act_token_idxs: torch.Tensor,
        act_features: torch.Tensor,
        act_counts: Optional[torch.Tensor] = None,
        return_aux: bool = False,
    ) -> Tuple[torch.Tensor, torch.Tensor] | Tuple[torch.Tensor, torch.Tensor, Dict[str, torch.Tensor]]:
        """
        Forward pass Action-In-Input com Pointer para os tokens codificados da Observation.
        Avalia dinamicamente cada ação legal k in {0..K-1} apontando para seu token-fonte.
        """
        encoded_tokens, fused = self.encode_observation_tokens(
            token_card_ids, token_zones, token_owners, token_scalars, global_vec
        )
        dev = encoded_tokens.device
        if act_kinds.dim() == 1:
            act_kinds = act_kinds.unsqueeze(0)
            act_token_idxs = act_token_idxs.unsqueeze(0)
            act_features = act_features.unsqueeze(0)

        kinds = act_kinds.to(device=dev, dtype=torch.long).clamp(0, 9)
        t_idxs = act_token_idxs.to(device=dev, dtype=torch.long)
        a_feats = act_features.to(device=dev, dtype=torch.float32)

        B, K = kinds.shape
        T, H = encoded_tokens.shape[1], encoded_tokens.shape[2]

        is_token_ptr = (t_idxs >= 0) & (t_idxs < T)
        safe_idxs = t_idxs.clamp(0, max(0, T - 1)).unsqueeze(-1).expand(B, K, H)
        gathered_tokens = torch.gather(encoded_tokens, dim=1, index=safe_idxs)
        special_tokens = self.special_token_embedding(kinds)
        src = torch.where(is_token_ptr.unsqueeze(-1), gathered_tokens, special_tokens)

        fused_exp = fused.unsqueeze(1).expand(B, K, H)
        kind_emb = self.action_kind_embedding(kinds)
        head_in = torch.cat([src, fused_exp, kind_emb, a_feats], dim=-1)
        logits = self.pointer_action_head(head_in).squeeze(-1)

        if act_counts is not None:
            counts = act_counts.to(device=dev, dtype=torch.long).view(B, 1)
            arange_k = torch.arange(K, device=dev).unsqueeze(0)
            logits = logits.masked_fill(arange_k >= counts, -1e4)

        value = self.value_head(self.value_dropout(fused))
        if return_aux:
            aux_dict = {
                "delta_hp": self.aux_delta_hp(fused),
                "turn_dmg": self.aux_turn_dmg(fused),
            }
            return logits, value, aux_dict

        return logits, value

    def evaluate_decision(
        self,
        decision: Any,
        device: Optional[str] = None,
    ) -> Tuple[np.ndarray, float]:
        """
        Avalia um objeto Decision de ai.env.decision via forward_pointer para as K ações legais.
        Retorna (probs_k: np.ndarray de shape (K,) somando 1.0, value: float).
        """
        legal_actions = getattr(decision, "legal_actions", ())
        k = len(legal_actions)
        if k == 0:
            return np.zeros(0, dtype=np.float32), 0.0

        was_training = self.training
        if was_training:
            self.eval()
        dev = torch.device(device) if device else self.slot_zones.device
        obs = decision.obs
        kinds = np.array([int(a.kind) for a in legal_actions], dtype=np.int64)
        t_idxs = np.array([int(a.token_idx) for a in legal_actions], dtype=np.int64)
        feats = np.stack([np.asarray(a.features, dtype=np.float32)[:8] for a in legal_actions], axis=0)

        try:
            with torch.inference_mode():
                logits, val = self.forward_pointer(
                    token_card_ids=torch.from_numpy(np.asarray(obs.token_card_ids)).to(dev),
                    token_zones=torch.from_numpy(np.asarray(obs.token_zones)).to(dev),
                    token_owners=torch.from_numpy(np.asarray(obs.token_owners)).to(dev),
                    token_scalars=torch.from_numpy(np.asarray(obs.token_scalars, dtype=np.float32)).to(dev),
                    global_vec=torch.from_numpy(np.asarray(obs.global_vec, dtype=np.float32)).to(dev),
                    act_kinds=torch.from_numpy(kinds).to(dev),
                    act_token_idxs=torch.from_numpy(t_idxs).to(dev),
                    act_features=torch.from_numpy(feats).to(dev),
                )
                probs_t = F.softmax(logits, dim=-1)
                probs = probs_t.cpu().numpy()[0]
                value = float(val.cpu().item())
            return probs, value
        finally:
            if was_training:
                self.train(True)

    def predict_observation_values(
        self,
        states: List[Mapping[str, Any]],
        device: Optional[str] = None,
    ) -> List[float]:
        """Avalia uma lista de estados brutos via Observation estruturada e retorna values [-1, 1]."""
        if not states:
            return []
        from ai.env.decision import build_observation

        was_training = self.training
        if was_training:
            self.eval()
        dev = torch.device(device) if device else self.slot_zones.device
        obs_list = [build_observation(st) for st in states]
        try:
            with torch.inference_mode():
                token_card_ids = torch.from_numpy(np.stack([np.asarray(o.token_card_ids) for o in obs_list], axis=0)).to(dev)
                token_zones = torch.from_numpy(np.stack([np.asarray(o.token_zones) for o in obs_list], axis=0)).to(dev)
                token_owners = torch.from_numpy(np.stack([np.asarray(o.token_owners) for o in obs_list], axis=0)).to(dev)
                token_scalars = torch.from_numpy(np.stack([np.asarray(o.token_scalars, dtype=np.float32) for o in obs_list], axis=0)).to(dev)
                global_vec = torch.from_numpy(np.stack([np.asarray(o.global_vec, dtype=np.float32) for o in obs_list], axis=0)).to(dev)
                _, fused = self.encode_observation_tokens(
                    token_card_ids, token_zones, token_owners, token_scalars, global_vec
                )
                vals = self.value_head(self.value_dropout(fused)).squeeze(-1).cpu().tolist()
                return [float(vals)] if isinstance(vals, (int, float)) else [float(v) for v in vals]
        finally:
            if was_training:
                self.train(True)

    def _encode_fused(self, x: torch.Tensor) -> torch.Tensor:
        batch_size = x.shape[0]
        global_features = x[:, :64]
        card_features = x[:, 64:]

        target_len = NUM_CARD_SLOTS * CARD_EMBEDDING_DIM
        if card_features.shape[1] < target_len:
            card_features = F.pad(card_features, (0, target_len - card_features.shape[1]))
        elif card_features.shape[1] > target_len:
            card_features = card_features[:, :target_len]

        card_tokens = card_features.view(batch_size, NUM_CARD_SLOTS, CARD_EMBEDDING_DIM)
        valid_slots = (card_tokens.abs().sum(dim=-1) > 1e-5)
        padding_mask = ~valid_slots
        all_pad = padding_mask.all(dim=-1)
        padding_mask[:, 0] = padding_mask[:, 0] & ~all_pad

        h_cards = self.card_proj(card_tokens) + self.zone_embedding(self.slot_zones).unsqueeze(0)
        encoded_cards = self.transformer(h_cards, src_key_padding_mask=padding_mask)
        h_global = self.global_proj(global_features).unsqueeze(1)
        attn_out, _ = self.cross_attn(
            query=h_global,
            key=encoded_cards,
            value=encoded_cards,
            key_padding_mask=padding_mask,
        )
        h_context = self.cross_norm(h_global + attn_out).squeeze(1)
        card_mask_weights = valid_slots.float().unsqueeze(-1)
        card_pool = (encoded_cards * card_mask_weights).sum(dim=1) / card_mask_weights.sum(dim=1).clamp(min=1.0)
        return self.fusion_fc(torch.cat([h_context, card_pool], dim=-1))

    def forward(
        self,
        x: torch.Tensor,
        return_aux: bool = False
    ) -> Tuple[torch.Tensor, torch.Tensor] | Tuple[torch.Tensor, torch.Tensor, Dict[str, torch.Tensor]]:
        """
        Recebe x no formato [batch, 832] (ou [batch, state_dim]).
        Sintetiza features globais e tokens de cartas por atenção e projeta nas saídas.
        """
        fused = self._encode_fused(x)
        policy_logits = self.policy_head(fused)
        if self.training and torch.is_grad_enabled():
            ptr_zero = sum(
                p.sum()
                for m in (
                    self.owner_embedding,
                    self.ext_zone_embedding,
                    self.token_scalar_proj,
                    self.action_kind_embedding,
                    self.special_token_embedding,
                    self.pointer_action_head,
                )
                for p in m.parameters()
            ) * 0.0
            policy_logits = policy_logits + ptr_zero
        value = self.value_head(self.value_dropout(fused))

        if return_aux:
            aux_dict = {
                "delta_hp": self.aux_delta_hp(fused),
                "turn_dmg": self.aux_turn_dmg(fused),
            }
            return policy_logits, value, aux_dict

        return policy_logits, value

    def predict_state(self, state_vector: np.ndarray, device: Optional[str] = None) -> Tuple[np.ndarray, float]:
        """Avalia um estado único e retorna probabilidades e value escalar em uma única transferência."""
        if self.training:
            self.eval()
        dev = torch.device(device) if device else self.slot_zones.device
        with torch.inference_mode():
            x = torch.from_numpy(np.asarray(state_vector, dtype=np.float32)).unsqueeze(0).to(dev)
            logits, val = self(x)
            probs_t = F.softmax(logits, dim=-1)
            out = torch.cat([probs_t, val], dim=-1).cpu().numpy()[0]
            probs = out[:-1]
            value = float(out[-1])
        return probs, value

    def predict_states(
        self,
        state_vectors: List[np.ndarray],
        device: Optional[str] = None,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Avalia múltiplos vetores de estado simultaneamente em batch.
        Retorna (probs, values) com probs [N, action_dim] e values [N, 1] em transferência única.
        """
        if not state_vectors if not isinstance(state_vectors, np.ndarray) else state_vectors.size == 0:
            return np.zeros((0, self.action_dim), dtype=np.float32), np.zeros((0, 1), dtype=np.float32)

        if self.training:
            self.eval()
        dev = torch.device(device) if device else self.slot_zones.device
        with torch.inference_mode():
            if isinstance(state_vectors, np.ndarray):
                batch_arr = np.asarray(state_vectors, dtype=np.float32)
            else:
                batch_arr = np.stack(state_vectors, axis=0).astype(np.float32, copy=False)
            x = torch.from_numpy(batch_arr).to(dev)
            logits, val = self(x)
            probs_t = F.softmax(logits, dim=-1)
            out = torch.cat([probs_t, val], dim=-1).cpu().numpy()
            probs = out[:, :-1]
            values = out[:, -1:]
        return probs, values

    def predict_value_with_uncertainty(
        self,
        state_vector: np.ndarray,
        num_samples: int = 8,
        device: Optional[str] = None,
        observation: Optional[Any] = None,
    ) -> Tuple[float, float]:
        """
        Estima o valor esperado e a incerteza epistêmica (desvio padrão sigma) do estado
        utilizando Monte Carlo Dropout (Gal & Ghahramani, 2016) sem mutar flags `.training`.
        Retorna (mean_value, uncertainty_sigma).
        """
        dev = torch.device(device) if device else self.slot_zones.device
        drop_p = float(getattr(self.value_dropout, "p", 0.15))

        if observation is not None and hasattr(self, "encode_observation_tokens"):
            with torch.no_grad():
                t_ids = torch.from_numpy(np.asarray(observation.token_card_ids)).to(dev)
                t_zones = torch.from_numpy(np.asarray(observation.token_zones)).to(dev)
                t_owners = torch.from_numpy(np.asarray(observation.token_owners)).to(dev)
                t_scalars = torch.from_numpy(np.asarray(observation.token_scalars, dtype=np.float32)).to(dev)
                g_vec = torch.from_numpy(np.asarray(observation.global_vec, dtype=np.float32)).to(dev)
                if t_ids.dim() == 1:
                    t_ids = t_ids.unsqueeze(0)
                    t_zones = t_zones.unsqueeze(0)
                    t_owners = t_owners.unsqueeze(0)
                    t_scalars = t_scalars.unsqueeze(0)
                    g_vec = g_vec.unsqueeze(0)
                _, fused = self.encode_observation_tokens(t_ids, t_zones, t_owners, t_scalars, g_vec)
                if num_samples <= 1:
                    return float(self.value_head(fused).squeeze(-1).item()), 0.0
                vals = self.value_head(F.dropout(fused.expand(num_samples, -1), p=drop_p, training=True))
                vals_sq = vals.squeeze(-1)
                return float(vals_sq.mean().item()), float(vals_sq.std(unbiased=True).item())

        if num_samples <= 1:
            _, val = self.predict_state(state_vector, device=device)
            return val, 0.0

        with torch.no_grad():
            arr = np.asarray(state_vector, dtype=np.float32)
            x = torch.from_numpy(arr if arr.ndim == 2 else np.expand_dims(arr, 0)).to(dev)
            if "forward" in self.__dict__:
                _, vals = self(x.repeat(num_samples, 1))
            else:
                fused = self._encode_fused(x)
                vals = self.value_head(F.dropout(fused.expand(num_samples, -1), p=drop_p, training=True))
            vals_sq = vals.squeeze(-1)
            mean_val = float(vals_sq.mean().item())
            sigma = float(vals_sq.std(unbiased=True).item())

        return mean_val, sigma

    def count_parameters(self) -> int:
        return sum(p.numel() for p in self.parameters() if p.requires_grad)

    def model_info(self) -> str:
        params = self.count_parameters()
        return (
            f"FaBCardTransformerNetwork (v2) | "
            f"{self.state_dim}-dim→{self.hidden_dim}×{self.num_layers}L-{self.num_heads}H→{self.action_dim}|1 | "
            f"{params:,} parâmetros"
        )

    # ══════════════════════════════════════════════════════════════════
    # EXTRAÇÃO DE VETOR DE ESTADO EM O(1) VIA EMBEDDINGS TENSORIAIS
    # ══════════════════════════════════════════════════════════════════

    @staticmethod
    def extract_state_vector(state: Dict[str, Any], player_id: int = 1) -> np.ndarray:
        """
        Converte o estado do Talishar em um vetor contíguo de 832 dimensões (Flat-Packed)
        usando lookup tensorial O(1) sem dependência de expressões regulares ou strings lentas.
        """
        vec = np.zeros(STATE_DIM, dtype=np.float32)
        if not isinstance(state, Mapping):
            return vec

        table, c2idx = _get_card_embeddings_table()
        global _CARD_EMBEDDINGS_NP, _CARD_EMBEDDINGS_LAST_TENSOR
        if _CARD_EMBEDDINGS_NP is None or _CARD_EMBEDDINGS_LAST_TENSOR is not table:
            _CARD_EMBEDDINGS_NP = table.numpy() if isinstance(table, torch.Tensor) else np.asarray(table, dtype=np.float32)
            _CARD_EMBEDDINGS_LAST_TENSOR = table
        table_np = _CARD_EMBEDDINGS_NP

        # ── 1. Contexto Global (Índices 0 a 31) ───────────────────────
        p_hp = float(state.get("playerHealth", state.get("yourHealth", 40)))
        o_hp = float(state.get("opponentHealth", state.get("theirHealth", 40)))
        vec[0] = p_hp / 40.0
        vec[1] = o_hp / 40.0

        resources = state.get("playerResources", [0, 0])
        fl_res = float(resources[0]) if isinstance(resources, (list, tuple)) and resources else 0.0
        vec[2] = min(fl_res / 10.0, 1.0)

        ap = float(state.get("playerAP", state.get("actionPoints", 1)))
        vec[3] = min(ap / 5.0, 1.0)

        # Fases do Turno (Índices 4 a 13)
        phase = str(state.get("turnPhase", state.get("phase", ""))).upper()
        for idx, p in enumerate(_PHASES_TUPLE):
            if p in phase:
                vec[4 + idx] = 1.0

        # Combat Chain (Índices 14 a 16)
        combat_chain = state.get("combatChain", [])
        if isinstance(combat_chain, (list, tuple)) and combat_chain:
            vec[14] = min(len(combat_chain) / 5.0, 1.0)
            curr_atk = combat_chain[0] if isinstance(combat_chain[0], Mapping) else {}
            atk_power = float(curr_atk.get("attackPower", curr_atk.get("power", 4)))
            vec[15] = min(atk_power / 15.0, 1.0)
            total_def = sum(float(c.get("defenseValue") or 0) for c in combat_chain[1:] if isinstance(c, Mapping))
            vec[16] = min(total_def / 15.0, 1.0)

        # Janela de Letalidade e Diferencial de Vida
        vec[17] = 1.0 if o_hp <= 6.0 else 0.0
        vec[18] = max(-1.0, min(1.0, (p_hp - o_hp) / 40.0))

        # Contagens de Zonas (Índices 19 a 25)
        deck_cards = state.get("playerDeck", ())
        grave_cards = state.get("playerDiscard", state.get("playerGraveyard", ()))
        banish_cards = state.get("playerBanish", ())
        soul_cards = state.get("playerSoul", ())
        allies = state.get("playerAllies", ())

        vec[19] = min(len(deck_cards) / 60.0, 1.0)
        vec[20] = min(len(grave_cards) / 40.0, 1.0)
        vec[21] = min(len(banish_cards) / 20.0, 1.0)
        vec[22] = min(len(soul_cards) / 10.0, 1.0)
        vec[23] = min(len(allies) / 5.0, 1.0)

        auras_tokens = list(state.get("playerAuras") or ()) + list(state.get("playerTokens") or ())
        gold_count = sum(1 for t in auras_tokens if isinstance(t, Mapping) and "gold" in str(t.get("cardNumber") or t.get("name", "")).lower())
        vec[24] = min(float(gold_count) / 4.0, 1.0)

        runechants = float(state.get("playerRunechants", 0) or 0)
        for a in (state.get("playerAuras") or ()):
            if isinstance(a, Mapping) and "runechant" in str(a.get("cardNumber", "")).lower():
                runechants += max(1, int(a.get("counters") or a.get("count") or 1))
        vec[25] = min(runechants / 10.0, 1.0)

        # Heróis e Formato (Índice 26)
        hero = str(state.get("playerHero", state.get("character", ""))).lower()
        vec[26] = 1.0 if (p_hp <= 20 or "young" in hero) else 0.0

        # Ciclo de Pitch e Densidade de Cores Vistas (Índices 27 e 28)
        pitch_cards = state.get("playerPitch", ())
        seen_cards = (list(grave_cards) if isinstance(grave_cards, (list, tuple)) else []) + (list(pitch_cards) if isinstance(pitch_cards, (list, tuple)) else [])
        if seen_cards:
            total_seen = len(seen_cards)
            blue_cnt = sum(1 for c in seen_cards if "blue" in str(c.get("cardNumber") if isinstance(c, Mapping) else c).lower())
            red_cnt = sum(1 for c in seen_cards if "red" in str(c.get("cardNumber") if isinstance(c, Mapping) else c).lower())
            vec[27] = blue_cnt / total_seen
            vec[28] = red_cnt / total_seen

        # Information State Público do Oponente e da Combat Chain (Índices 29 a 63)
        o_hand_cnt = float(state.get("opponentHandCount", state.get("theirHandCount", len(state.get("opponentHand") or ()))) or 0)
        o_deck_cnt = float(state.get("opponentDeckCount", state.get("theirDeckCount", len(state.get("opponentDeck") or ()))) or 0)
        o_grave = state.get("opponentDiscard", state.get("theirDiscard", ())) or ()
        o_banish = state.get("opponentBanish", state.get("theirBanish", ())) or ()
        o_arsenal = state.get("opponentArsenal", state.get("opponentArse", state.get("theirArsenal", ()))) or ()

        vec[29] = min(o_hand_cnt / 8.0, 1.0)
        vec[30] = min(o_deck_cnt / 60.0, 1.0)
        vec[31] = min(float(len(o_grave)) / 40.0, 1.0)
        vec[32] = min(float(len(o_banish)) / 20.0, 1.0)
        vec[33] = min(float(len(o_arsenal)) / 2.0, 1.0)

        o_equip = state.get("opponentEquipment", state.get("theirEquipment", ())) or ()
        o_eq_def = 0.0
        o_eq_active = 0
        o_wep_pow = 0.0
        if isinstance(o_equip, (list, tuple)):
            for eq in o_equip:
                if isinstance(eq, Mapping):
                    is_broken = bool(eq.get("broken") or eq.get("isBroken") or eq.get("status") == 0 or eq.get("numUses") == 0)
                    eq_id = str(eq.get("cardNumber") or eq.get("name", "")).lower().strip()
                    eq_idx = c2idx.get(eq_id, 0)
                    if not is_broken:
                        o_eq_active += 1
                        if "defense" in eq or "block" in eq or "defenseValue" in eq:
                            o_eq_def += max(0.0, float(eq.get("defense", eq.get("block", eq.get("defenseValue", 0))) or 0))
                        elif 0 < eq_idx < len(table_np):
                            o_eq_def += max(0.0, float(table_np[eq_idx, 2] * 5.0))
                    if "power" in eq or "attackPower" in eq:
                        w_pow = float(eq.get("power", eq.get("attackPower", 0)) or 0)
                    elif 0 < eq_idx < len(table_np):
                        w_pow = float(table_np[eq_idx, 1] * 10.0)
                    else:
                        w_pow = 0.0
                    if w_pow > o_wep_pow:
                        o_wep_pow = w_pow
                elif isinstance(eq, str) and eq:
                    o_eq_active += 1
                    eq_idx = c2idx.get(eq.lower().strip(), 0)
                    if 0 < eq_idx < len(table_np):
                        o_eq_def += max(0.0, float(table_np[eq_idx, 2] * 5.0))
                        w_pow = float(table_np[eq_idx, 1] * 10.0)
                        if w_pow > o_wep_pow:
                            o_wep_pow = w_pow

        o_weapons = state.get("opponentWeapons", state.get("theirWeapons", ())) or ()
        if isinstance(o_weapons, (list, tuple)):
            for wep in o_weapons:
                if isinstance(wep, Mapping):
                    w_pow = float(wep.get("power", wep.get("attackPower", 0)) or 0)
                    if w_pow <= 0.0:
                        w_id = str(wep.get("cardNumber") or wep.get("name", "")).lower().strip()
                        w_idx = c2idx.get(w_id, 0)
                        if 0 < w_idx < len(table_np):
                            w_pow = float(table_np[w_idx, 1] * 10.0)
                    if w_pow > o_wep_pow:
                        o_wep_pow = w_pow
                elif isinstance(wep, str) and wep:
                    w_idx = c2idx.get(wep.lower().strip(), 0)
                    if 0 < w_idx < len(table_np):
                        w_pow = float(table_np[w_idx, 1] * 10.0)
                        if w_pow > o_wep_pow:
                            o_wep_pow = w_pow

        vec[34] = min(o_eq_def / 10.0, 1.0)
        vec[35] = min(float(o_eq_active) / 4.0, 1.0)
        vec[36] = min(o_wep_pow / 8.0, 1.0)

        p_frost = float(state.get("playerFrostbites", 0) or 0)
        p_blood = float(state.get("playerBloodrot", 0) or 0)
        p_seismic = float(state.get("playerSeismic", 0) or 0)
        for t in auras_tokens:
            if isinstance(t, Mapping):
                t_slug = str(t.get("cardNumber") or t.get("name", "")).lower()
                cnt = max(1, int(t.get("counters") or t.get("count") or 1))
                if "frostbite" in t_slug and not state.get("playerFrostbites"):
                    p_frost += cnt
                elif "bloodrot" in t_slug and not state.get("playerBloodrot"):
                    p_blood += cnt
                elif "seismic" in t_slug and not state.get("playerSeismic"):
                    p_seismic += cnt
        o_runechants = float(state.get("opponentRunechants", state.get("theirRunechants", 0)) or 0)
        if not o_runechants:
            for a in (state.get("opponentAuras") or state.get("theirAuras") or ()):
                if isinstance(a, Mapping) and "runechant" in str(a.get("cardNumber") or a.get("name", "")).lower():
                    o_runechants += max(1, int(a.get("counters") or a.get("count") or 1))
        vec[37] = min(p_frost / 5.0, 1.0)
        vec[38] = min(p_blood / 3.0, 1.0)
        vec[39] = min(p_seismic / 3.0, 1.0)
        vec[40] = min(o_runechants / 10.0, 1.0)

        active_chain = state.get("activeChainLink", {})
        if isinstance(active_chain, Mapping):
            vec[41] = 1.0 if (active_chain.get("hasGoAgain") or active_chain.get("goAgain") or active_chain.get("has_go_again")) else 0.0
            vec[42] = 1.0 if (active_chain.get("dominate") or active_chain.get("hasDominate")) else 0.0
            vec[43] = 1.0 if (active_chain.get("overpower") or active_chain.get("hasOverpower")) else 0.0
            vec[44] = 1.0 if (active_chain.get("phantasm") or active_chain.get("hasPhantasm")) else 0.0
            vec[45] = 1.0 if (active_chain.get("hasOnHit") or active_chain.get("onHit") or active_chain.get("wager")) else 0.0
        vec[46] = min(float(state.get("arcaneDamage", 0) or 0) / 10.0, 1.0)

        vec[47] = min(float(state.get("playerIntellect", 4) or 4) / 5.0, 1.0)
        vec[48] = min(float(state.get("opponentIntellect", 4) or 4) / 5.0, 1.0)
        o_pitch = state.get("opponentPitch", state.get("theirPitch", ())) or ()
        o_seen = (list(o_grave) if isinstance(o_grave, (list, tuple)) else []) + (list(o_pitch) if isinstance(o_pitch, (list, tuple)) else [])
        if o_seen:
            o_tot = len(o_seen)
            o_blue = sum(1 for c in o_seen if "blue" in str(c.get("cardNumber") if isinstance(c, Mapping) else c).lower() or (isinstance(c, Mapping) and c.get("pitch") == 3))
            o_red = sum(1 for c in o_seen if "red" in str(c.get("cardNumber") if isinstance(c, Mapping) else c).lower() or (isinstance(c, Mapping) and c.get("pitch") == 1))
            vec[49] = o_blue / o_tot
            vec[50] = o_red / o_tot

        vec[51] = max(-1.0, min(1.0, (len(deck_cards) - o_deck_cnt) / 60.0))

        hand = state.get("playerHand", ())
        hand_pwr = 0.0
        hand_def = 0.0
        hand_pitch = 0.0
        if isinstance(hand, (list, tuple)):
            for c in hand:
                c_id = ""
                if isinstance(c, Mapping):
                    c_id = str(c.get("cardNumber") or c.get("name", "")).lower().strip()
                elif isinstance(c, str):
                    c_id = c.lower().strip()
                c_idx = c2idx.get(c_id, 0)
                if isinstance(c, Mapping) and ("power" in c or "attackPower" in c):
                    hand_pwr += max(0.0, float(c.get("power", c.get("attackPower", 0)) or 0))
                elif 0 < c_idx < len(table_np):
                    hand_pwr += max(0.0, float(table_np[c_idx, 1] * 10.0))

                if isinstance(c, Mapping) and ("defense" in c or "block" in c or "defenseValue" in c):
                    hand_def += max(0.0, float(c.get("defense", c.get("block", c.get("defenseValue", 0))) or 0))
                elif 0 < c_idx < len(table_np):
                    hand_def += max(0.0, float(table_np[c_idx, 2] * 5.0))

                if isinstance(c, Mapping) and "pitch" in c:
                    hand_pitch += max(0.0, float(c.get("pitch", 0) or 0))
                elif 0 < c_idx < len(table_np):
                    hand_pitch += float(table_np[c_idx, 3] + 2.0 * table_np[c_idx, 4] + 3.0 * table_np[c_idx, 5])
                elif "blue" in c_id:
                    hand_pitch += 3.0
                elif "yellow" in c_id:
                    hand_pitch += 2.0
                elif "red" in c_id:
                    hand_pitch += 1.0

        arsenal = state.get("playerArsenal") or state.get("playerArse") or ()
        turn_no = float(state.get("turnNo", state.get("turn", state.get("turnNumber", 1))) or 1)
        vec[52] = min(hand_pwr / 25.0, 1.0)
        vec[53] = min(hand_def / 15.0, 1.0)
        vec[54] = min(hand_pitch / 12.0, 1.0)
        vec[55] = min(float(len(hand) if isinstance(hand, (list, tuple)) else 0) / 8.0, 1.0)
        vec[56] = min(float(len(arsenal) if isinstance(arsenal, (list, tuple)) else 0) / 2.0, 1.0)
        vec[57] = min(float(state.get("numChainLinks", len(combat_chain)) or 0) / 6.0, 1.0)
        vec[58] = min(turn_no / 30.0, 1.0)
        vec[59] = 1.0 if turn_no <= 1.0 else 0.0
        vec[60] = 1.0 if bool(state.get("amIActivePlayer", True)) else 0.0

        o_allies = state.get("opponentAllies", state.get("theirAllies", ())) or ()
        opp_items = state.get("opponentItems") or state.get("theirItems") or ()
        equip = state.get("playerEquipment", ())
        p_eq_def = 0.0
        if isinstance(equip, (list, tuple)):
            for eq in equip:
                if isinstance(eq, Mapping):
                    is_broken = bool(eq.get("broken") or eq.get("isBroken") or eq.get("status") == 0 or eq.get("numUses") == 0)
                    if not is_broken:
                        if "defense" in eq or "block" in eq or "defenseValue" in eq:
                            p_eq_def += max(0.0, float(eq.get("defense", eq.get("block", eq.get("defenseValue", 0))) or 0))
                        else:
                            eq_id = str(eq.get("cardNumber") or eq.get("name", "")).lower().strip()
                            eq_idx = c2idx.get(eq_id, 0)
                            if 0 < eq_idx < len(table_np):
                                p_eq_def += max(0.0, float(table_np[eq_idx, 2] * 5.0))
        vec[61] = min(float(len(o_allies) if isinstance(o_allies, (list, tuple)) else 0) / 5.0, 1.0)
        vec[62] = min(float(len(opp_items) if isinstance(opp_items, (list, tuple)) else 0) / 5.0, 1.0)
        vec[63] = min(p_eq_def / 10.0, 1.0)

        # ── 2. Preenchimento de Slots de Cartas em O(1) (Índices 64 a 831) ──
        def _fill_slot(slot_idx: int, card_dict_or_name: Any):
            if slot_idx >= NUM_CARD_SLOTS:
                return
            c_id = ""
            if isinstance(card_dict_or_name, Mapping):
                c_id = str(card_dict_or_name.get("cardNumber") or card_dict_or_name.get("name", "")).lower().strip()
            elif isinstance(card_dict_or_name, str):
                c_id = card_dict_or_name.lower().strip()

            idx = c2idx.get(c_id, 0)
            if idx > 0 and idx < len(table_np):
                start = 64 + (slot_idx * CARD_EMBEDDING_DIM)
                end = start + CARD_EMBEDDING_DIM
                vec[start:end] = table_np[idx]

        # Slots 0..7: Mão (até 8 cartas)
        if isinstance(hand, (list, tuple)):
            for i, c in enumerate(hand[:8]):
                _fill_slot(i, c)

        # Slots 8..11: Equipamentos (4 slots)
        if isinstance(equip, (list, tuple)):
            for i, eq in enumerate(equip[:4]):
                _fill_slot(8 + i, eq)

        # Slots 12..13: Arsenal (até 2 slots)
        if isinstance(arsenal, (list, tuple)):
            for i, ars in enumerate(arsenal[:2]):
                _fill_slot(12 + i, ars)

        # Slot 14: Active Chain Link
        if isinstance(active_chain, Mapping) and active_chain.get("cardNumber"):
            _fill_slot(14, active_chain.get("cardNumber"))

        # Slot 15: Opponent Key Arena Threat (ex: Boom Grenade armada)
        if isinstance(opp_items, (list, tuple)) and opp_items:
            # Seleciona o primeiro item perigoso da arena
            _fill_slot(15, opp_items[0])

        return vec


# Alias retrocompatível para evitar quebras em módulos existentes
FaBPolicyValueNetwork = FaBCardTransformerNetwork


# ══════════════════════════════════════════════════════════════════
# FÁBRICA E CARREGAMENTO DE MODELO
# ══════════════════════════════════════════════════════════════════

def get_device() -> torch.device:
    if torch.cuda.is_available():
        return torch.device("cuda:0")
    return torch.device("cpu")


def atomic_torch_save(state_dict: Any, filepath: str) -> None:
    """Salva checkpoint PyTorch atomicamente com file_lock + .tmp + os.replace."""
    from ai.experience_collector import file_lock

    parent = os.path.dirname(filepath)
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp_path = f"{filepath}.tmp.{os.getpid()}"
    with file_lock(filepath):
        try:
            torch.save(state_dict, tmp_path)
            os.replace(tmp_path, filepath)
        except Exception:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise


def create_model(
    checkpoint_path: str = None,
    device: str = None,
    strict_load: bool = False,
) -> Tuple[FaBCardTransformerNetwork, torch.device]:
    """
    Cria ou carrega um modelo FaBCardTransformerNetwork (v2).
    Infere dimensões do checkpoint carregado para portabilidade entre perfis de hardware.
    """
    dev = torch.device(device) if device else get_device()
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    if not checkpoint_path:
        env_ckpt_dir = os.environ.get("FAB_CHECKPOINT_DIR")
        if env_ckpt_dir:
            teacher_path = os.path.join(env_ckpt_dir, "teacher_latest.pt")
            legacy_path = os.path.join(env_ckpt_dir, "model_latest.pt")
        else:
            try:
                from config.settings import SETTINGS
                teacher_path = SETTINGS.teacher_checkpoint
            except Exception:
                teacher_path = os.path.join(base_dir, "data", "checkpoints", "teacher_latest.pt")
            legacy_path = os.path.join(base_dir, "data", "model_latest.pt")

        if os.path.exists(legacy_path) and (
            not os.path.exists(teacher_path)
            or os.path.getmtime(legacy_path) > os.path.getmtime(teacher_path)
        ):
            checkpoint_path = legacy_path
        else:
            checkpoint_path = teacher_path

    if checkpoint_path and os.path.exists(checkpoint_path):
        try:
            loaded = torch.load(checkpoint_path, map_location=dev, weights_only=True)
            state_dict = (
                loaded["model_state_dict"]
                if isinstance(loaded, dict) and "model_state_dict" in loaded
                else loaded
            )
            inferred_hidden = (
                int(state_dict["global_proj.0.weight"].shape[0])
                if "global_proj.0.weight" in state_dict
                else None
            )
            inferred_action = (
                int(state_dict["policy_head.3.weight"].shape[0])
                if "policy_head.3.weight" in state_dict
                else None
            )
            inferred_layers = (
                max((int(k.split(".")[2]) for k in state_dict if k.startswith("transformer.layers.")), default=1) + 1
            )
            model = FaBCardTransformerNetwork(
                hidden_dim=inferred_hidden,
                action_dim=inferred_action,
                num_layers=inferred_layers,
            ).to(dev)
            model.load_state_dict(state_dict, strict=strict_load)
            print(f"[Modelo] ✓ Checkpoint v2 carregado (100%): {checkpoint_path}")
        except Exception as e:
            model = FaBCardTransformerNetwork().to(dev)
            bak_path = f"{checkpoint_path}.corrupted.bak"
            logging.error(f"[Modelo] ⚠ Falha ao carregar checkpoint '{checkpoint_path}': {e}. Criando backup '{bak_path}' e mantendo checkpoint sem sobrescrita.")
            print(f"[Modelo] ⚠ Checkpoint incompatível ou corrompido ({e}). Criando backup em: {bak_path}. NÃO sobrescrevendo o arquivo original.")
            try:
                shutil.copyfile(checkpoint_path, bak_path)
            except Exception as be:
                logging.error(f"[Modelo] ⚠ Falha ao copiar arquivo para backup: {be}")
            print(f"[Modelo] {model.model_info()}")
            return model, dev
    else:
        model = FaBCardTransformerNetwork().to(dev)
        atomic_torch_save(model.state_dict(), checkpoint_path)
        print(f"[Modelo] ✓ Novo modelo v2 inicializado e salvo em: {checkpoint_path}")

    print(f"[Modelo] {model.model_info()}")
    return model, dev


# Alias retrocompatível
load_model = create_model
