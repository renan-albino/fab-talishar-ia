"""
ai/policy/engine.py
===================
PolicyEngine: Motor de Decisão Híbrido com Poda Tática Baseada em Regras de Flesh and Blood.
"""

import os
import torch
from typing import Dict, List, Optional, Tuple, Any


from ..model import FaBPolicyValueNetwork, create_model, get_device
from ..ismcts_logger import ISMCTSLogger

from .card_evaluator import (
    extract_card_info,
    calculate_available_resources,
    get_weapon_cost,
    get_all_known_zone_cards,
)
from .attack_pruner import select_best_attack
from .defense_pruner import select_defense_blocks
from .pitch_pruner import select_best_pitch_card
from .arsenal_pruner import select_arsenal_card


class PolicyEngine:
    """Motor de Decisão Híbrido (ISMCTS / MCTS + Rede Neural Policy-Value + Heurísticas de FaB)."""

    @property
    def cards_db(self) -> dict:
        """Expõe o banco de cartas para módulos consumidores do bot runtime."""
        from .constants import _get_cards_db
        return _get_cards_db()

    def __init__(
        self,
        hero_name: str = "generic",
        model_path: str = None,
        use_gpu: bool = True,
        num_mcts_sims: int = None,
        room_id: str = "unknown",
        ismcts_concurrency: Optional[str] = None,
        epoch_ratio: Optional[float] = None,
    ):
        self.hero_name = hero_name
        from ..hero_strategies import get_hero_strategy
        self.strategy: Any = get_hero_strategy(hero_name)
        self.room_id = room_id
        self.ismcts_concurrency = ismcts_concurrency

        try:
            from config.settings import SETTINGS
            default_model_path = SETTINGS.teacher_checkpoint
            default_mcts_sims = SETTINGS.mcts_simulations
            default_device = torch.device(SETTINGS.device if use_gpu else "cpu")
            default_epoch_ratio = float(getattr(SETTINGS, "epoch_ratio", 0.0))
        except Exception:
            default_model_path = "data/checkpoints/teacher_latest.pt"
            default_mcts_sims = 25
            default_device = get_device() if use_gpu else torch.device("cpu")
            default_epoch_ratio = 0.0

        self.num_mcts_sims = num_mcts_sims if num_mcts_sims is not None else default_mcts_sims
        self.device = default_device
        self.epoch_ratio = float(epoch_ratio) if epoch_ratio is not None else default_epoch_ratio
        self.model = None

        target_path = model_path or default_model_path
        if target_path and os.path.exists(target_path):
            try:
                self.model, _ = create_model(target_path, str(self.device))
            except Exception as e:
                print(f"[PolicyEngine] Aviso ao inicializar modelo PyTorch: {e}")

        # Motor MCTS clássico (para estados com informação completa ou fallback)
        from ..mcts import MCTSEngine, ISMCTSEngine
        self.mcts = MCTSEngine(
            model=self.model,
            device=str(self.device),
            single_player_tree=True,
            epoch_ratio=self.epoch_ratio,
        )

        # Motor ISMCTS (para estados com mão oculta do oponente)
        self.ismcts = ISMCTSEngine(
            model=self.model,
            device=str(self.device),
            concurrency_mode=self.ismcts_concurrency,
        )
        self.mcts.epoch_ratio = self.epoch_ratio
        self.ismcts.epoch_ratio = self.epoch_ratio
        if hasattr(self.ismcts, "_mcts"):
            self.ismcts._mcts.epoch_ratio = self.epoch_ratio

        # Logger de decisões ISMCTS
        self.ismcts_logger = ISMCTSLogger(
            room_id=self.room_id,
            hero=self.hero_name,
        )

    def set_model(self, model: FaBPolicyValueNetwork, device: torch.device = None):
        """Atualiza a rede neural de política e valor nos motores MCTS existentes."""
        self.model = model
        if device:
            self.device = device
        dev_str = str(self.device)
        if getattr(self, "mcts", None) is not None:
            self.mcts.model = self.model
            self.mcts.device = dev_str
            if hasattr(self.mcts, "_obs_eval_cache"):
                self.mcts._obs_eval_cache.clear()
        else:
            from ..mcts import MCTSEngine
            self.mcts = MCTSEngine(
                model=self.model,
                device=dev_str,
                single_player_tree=True,
                epoch_ratio=self.epoch_ratio,
            )
        if getattr(self, "ismcts", None) is not None:
            if hasattr(self.ismcts, "set_model"):
                self.ismcts.set_model(self.model, dev_str)
            else:
                self.ismcts.model = self.model
                self.ismcts.device = dev_str
            if hasattr(self.ismcts, "_mcts") and hasattr(self.ismcts._mcts, "_obs_eval_cache"):
                self.ismcts._mcts._obs_eval_cache.clear()
        else:
            from ..mcts import ISMCTSEngine
            self.ismcts = ISMCTSEngine(
                model=self.model,
                device=dev_str,
                concurrency_mode=self.ismcts_concurrency,
            )
            self.ismcts.epoch_ratio = self.epoch_ratio
            if hasattr(self.ismcts, "_mcts"):
                self.ismcts._mcts.epoch_ratio = self.epoch_ratio

    def update_room_id(self, room_id: str, hero_name: str = None) -> None:
        """Atualiza room_id e hero do logger (chamado após o sideboard)."""
        self.room_id = room_id
        if hero_name:
            self.hero_name = hero_name
            from ..hero_strategies import get_hero_strategy
            self.strategy = get_hero_strategy(hero_name)
        self.ismcts_logger = ISMCTSLogger(
            room_id=self.room_id,
            hero=self.hero_name,
        )

    def get_weapon_cost(self, weapon_name: str, equip_dict: dict = None, state: dict = None, eq: dict = None) -> int:
        """Retorna o custo em recursos para ativar a arma ou habilidade de equipamento."""
        target_eq = eq if eq is not None else equip_dict
        return get_weapon_cost(
            weapon_name,
            eq=target_eq,
            state=state,
            hero_name=self.hero_name,
            strategy=self.strategy,
        )

    @staticmethod
    def get_all_known_zone_cards(state: dict) -> Dict[str, List[dict]]:
        """Retorna um mapa consolidado de todas as cartas em todas as zonas do jogo."""
        return get_all_known_zone_cards(state)

    def extract_card_info(self, card: dict) -> dict:
        """Extrai e normaliza atributos de cartas a partir do snapshot e banco de dados."""
        return extract_card_info(card)

    def calculate_available_resources(self, state: dict) -> Tuple[int, int]:
        """Calcula recursos flutuantes atuais e potencial total de pitch da mão."""
        return calculate_available_resources(state)

    def is_hero_ability_active(self, state: dict) -> bool:
        """Verifica polimorficamente se a habilidade ativa do herói atual está habilitada."""
        return self.strategy.is_hero_ability_active(state)

    def is_teklovossen_ability_active(self, state: dict) -> bool:
        """Alias para is_hero_ability_active (compatibilidade com versões anteriores)."""
        return self.is_hero_ability_active(state)

    def select_best_attack(self, state: dict, unpayable_set: Optional[set] = None) -> Optional[Dict[str, Any]]:
        """Seleciona o melhor candidato de ataque coordenando podas e busca ISMCTS/MCTS."""
        return select_best_attack(self, state, unpayable_set=unpayable_set)

    def select_defense_blocks(self, state: dict, value_uncertainty: Optional[float] = None) -> List[Tuple[int, str, str, int]]:
        """Seleciona a melhor combinação de bloqueadores otimizando breakpoints e preservando contra-ataque."""
        return select_defense_blocks(self, state, value_uncertainty=value_uncertainty)

    def select_best_pitch_card(self, state: dict, target_cost: int = 1) -> Optional[Tuple[int, str, int]]:
        """Delega a escolha de pitch para o pruner especializado."""
        return select_best_pitch_card(self, state, target_cost)

    def select_arsenal_card(self, state: dict) -> Optional[Tuple[str, str]]:
        """Seleciona a melhor carta para o Arsenal respeitando a proibição de pitch e modo cavar."""
        return select_arsenal_card(self, state)

    def calculate_adaptive_budget(
        self,
        state: dict,
        legal_actions: List[dict],
        base_sims: Optional[int] = None,
        delta_eval: Optional[float] = None,
        priors: Optional[Any] = None,
        is_critical: Optional[bool] = None,
        value_uncertainty: Optional[float] = None,
    ) -> int:
        """Calcula o orçamento adaptativo de simulações MCTS/ISMCTS para a decisão atual."""
        from ..mcts.ismcts import calculate_adaptive_mcts_budget
        ref_sims = base_sims if base_sims is not None else self.num_mcts_sims
        return calculate_adaptive_mcts_budget(
            base_sims=ref_sims,
            legal_actions=legal_actions,
            priors=priors,
            delta_eval=delta_eval,
            state=state,
            is_critical=is_critical,
            value_uncertainty=value_uncertainty,
        )
