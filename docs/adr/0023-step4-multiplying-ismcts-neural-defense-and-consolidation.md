# ADR-0023: Single-Tree IS-MCTS Multi-Ply, Defesa Guiada por Rede Neural e Consolidação Ponytail

- **Status:** Aceito e Implementado
- **Data:** 2026-12-20
- **Contexto:** Evolução do motor de busca e decisão tática pós-ADR-0022 (Step 4), habilitando treinamento direto em `Single-Tree IS-MCTS` (`--use-ismcts`), eliminação do bypass heurístico em defesa/reações quando a rede neural está ativa e consolidação de caches de banco de cartas/semântica.

---

## 1. Decisões Implementadas

### 1.1 Single-Tree IS-MCTS Depth-2 Limpo & Tempo de Go Again (`ai/mcts/ismcts.py`, `ai/training/orchestrator.py`)
- Corrigido `_match_depth2_active` em `ai/mcts/ismcts.py` para indexar nós filhos de profundidade 2 por assinatura canônica de ação (`type:name:slot_idx`) por mundo determinizado, limpando `parent_node.pending` após expansão inicial para evitar vazamento entre mãos oponentes incompatíveis.
- Adicionado bônus de tempo limitado (`+0.04 * min(3, len(playerHand))`, clamp `[-1.0, 1.0]`) na continuação de ataques com **Go Again** quando `playerAP > 0` e há cartas restantes na mão.
- Adicionada flag `--use-ismcts` ao `GPUTrainingOrchestrator` (`ai/training/orchestrator.py`) para destilar diretamente alvos de política do `Single-Tree IS-MCTS` em self-play headless.

### 1.2 Decisão Guiada por Rede Neural em Defesa, Reações e Priors (`ai/policy/`, `ai/mcts/standard_mcts.py`, `ai/bot_runtime/phase_decider.py`)
- **Prior Shaping Clamped (`standard_mcts.py`):** Limitado o deslocamento de logit heurístico em `[-3.0, 3.0]` quando `used_pointer_priors` está ativo, impedindo que diferenças heurísticas extremas anulem priors da cabeça Pointer antes da busca.
- **Propagação de `epoch_ratio` e `set_model` in-place (`ai/policy/engine.py`):** `PolicyEngine` propaga `epoch_ratio` para `MCTSEngine` e `ISMCTSEngine` e atualiza `.model`/`.device` in-place em `set_model` sem reconstruir os motores.
- **Defesa Neural (`ai/policy/defense_pruner.py`):** `solve_knapsack_defense` só retorna diretamente quando `engine.model is None` ou `mcts_sims <= 0`; com rede ativa, reforça o score das cartas da solução Knapsack (`+6.0`) para que `evaluate_decision` e `ISMCTS` avaliem todas as opções.
- **Reações Neurais (`ai/bot_runtime/phase_decider.py`):** Quando há múltiplas Attack/Defense Reactions e `engine.model.evaluate_decision` está disponível, a escolha é ranqueada pela cabeça Pointer em vez de selecionar cegamente `reaction_candidates[0]`.

### 1.3 Consolidação Ponytail & Cache de Pools (`ai/policy/`, `ai/game_simulator.py`, `ai/mcts/world_generator.py`)
- Unificados os 4 carregadores duplicados de `fab_cards_db.json` em `ai/policy/constants.py` (`get_cards_db()`), os 3 carregadores de `fab_card_semantics.json` em `ai/policy/card_semantics.py` (`get_card_semantics_db()`) e `DANGEROUS_ON_HITS` em `ai/game_simulator.py` (remoção líquida de 95 linhas).
- Adicionado `_CLASS_CARDS_CACHE` (limite 256 entradas) em `ai/mcts/world_generator.py`, acelerando o `benchmark_mcts.py --engine single_tree` de `666.8` para `701.2 rollouts/s` (`p50`: `23.3ms` → `21.1ms`, `p95`: `162.6ms` → `140.6ms`).

---

## 2. Validação & SPRT

- **Vazão MCTS (`single_tree`):** `701.2 rollouts/s`, `p50 = 21.1ms` (+5.2% throughput, -9.4% latência p50).
- **Smoke Tests & Suíte Pytest:** `628/628` testes unitários passando; `199/199` `py_compile`, `14/14` fachadas.
- **SPRT Pós-Treino Multi-Ply (`phase_b_champion.pt` Ep 778 vs `phase_a_champion.pt` Ep 673):** `19W–16L–5D` (`53.75%`, `LLR = +0.1000`).
