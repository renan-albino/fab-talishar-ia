# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase.

## Before exploring, read these

- **`CONTEXT.md`** at the repo root: The canonical glossary for all domain concepts, rules, and architecture terms, including explicit `_Avoid_` constraints to prevent terminological drift.
- **`docs/adr/`**: Read the Architectural Decision Records (ADRs) that touch the area you are about to work in:
  - [ADR-0001-modular-package-decomposition.md](../adr/ADR-0001-modular-package-decomposition.md): Decomposição dos 9 monólitos em pacotes coesos (`ai/bot_runtime/`, `ai/policy/`, `ai/mcts/`, `ai/training/`, `deck_manager/`, `stats/`, `ui/`) mantendo fachadas retrocompatíveis.
  - [ADR-0002-parallel-ismcts-multithreading.md](../adr/ADR-0002-parallel-ismcts-multithreading.md): Paralelização do ISMCTS através de determinizações independentes de mundos concorrentes com `ThreadPoolExecutor`.
  - [ADR-0004-arsenal-cr315-and-digging-mode.md](../adr/ADR-0004-arsenal-cr315-and-digging-mode.md): Poda estrita de Arsenal conforme CR 3.1.5 e Heurística de Modo Cavar (CR 4.3.2) para desobstrução de mãos travadas.
  - [ADR-0005-setup-templates-vs-git-submodules.md](../adr/ADR-0005-setup-templates-vs-git-submodules.md): Desacoplamento via `setup_templates/` contra forks/submódulos do Talishar para imunidade a quebras upstream.
  - [ADR-0006-asymmetric-distillation-mcts-visit-targets.md](../adr/ADR-0006-asymmetric-distillation-mcts-visit-targets.md): Distilação assimétrica usando vetor de visitas ISMCTS ($\pi_{\text{MCTS}}$) e alvos auxiliares KataGo.
  - [ADR-0007-card-transformer-and-generic-arena-semantics.md](../adr/ADR-0007-card-transformer-and-generic-arena-semantics.md): Arquitetura Transformer Dual-Head e compreensão semântica holística de arena.
  - [ADR-0008-hybrid-ismcts-concurrency-and-actor-evaluator.md](../adr/ADR-0008-hybrid-ismcts-concurrency-and-actor-evaluator.md): Concorrência híbrida ISMCTS (threads, multiprocessing, direct_gpu) e lazy GPU probe.
  - [ADR-0009-architecture-rewrite-pydantic-sqlite-immutable-state.md](../adr/ADR-0009-architecture-rewrite-pydantic-sqlite-immutable-state.md): Transição arquitetural para Pydantic, Imutabilidade no MCTS, Treinamento Headless in-memory e Banco de Dados SQLite3 transacional (Deprecia o ADR-0003).
  - [ADR-0010-adaptive-thread-scaling-and-liveness-supervision.md](../adr/ADR-0010-adaptive-thread-scaling-and-liveness-supervision.md): Alocação adaptativa de threads CPU PyTorch (anti-thrashing) e supervisão de liveness por atividade real.
  - [ADR-0011-comprehensive-rules-mechanics-and-arena-tokens.md](../adr/ADR-0011-comprehensive-rules-mechanics-and-arena-tokens.md): Integração formal das Comprehensive Rules (CR 7/8), evasões de combate (Dominate, Overpower, Phantasm, Piercing) e gestão dinâmica de tokens de arena (Quicken, Agility, Frostbite, Inertia, Bloodrot).
  - [ADR-0012-causal-dynamic-tuning-and-mcts-per-enhancements.md](../adr/ADR-0012-causal-dynamic-tuning-and-mcts-per-enhancements.md): Auto-tuning causal com Hand Value Conversion Rate (HVCR), Pitch Stacking no ISMCTS, ruído de Dirichlet calibrado, decaimento de temperatura knapsack-NN e amostragem estratificada no PER.
  - [ADR-0013-shadow-mode-simulator-fidelity.md](../adr/ADR-0013-shadow-mode-simulator-fidelity.md): Modo Sombra (Shadow Mode) para interceptação passiva e medição de fidelidade do `GameSimulator` em SQLite.
  - [ADR-0014-zero-copy-state-evaluation-and-dynamic-batching.md](../adr/ADR-0014-zero-copy-state-evaluation-and-dynamic-batching.md): Extração zero-copy de vetor de estado, memoização de folhas MCTS, spooling atômico de trajetórias e `ThreadBatchedEvaluator`.
  - [ADR-0015-dynamic-go-again-resolver-and-attack-sequencing.md](../adr/ADR-0015-dynamic-go-again-resolver-and-attack-sequencing.md): Resolvedor dinâmico de Go Again (`go_again_resolver.py`) e poda rígida de sequenciamento de ataques.
  - [ADR-0016-1ply-memoized-mcts-and-fast-immutability.md](../adr/ADR-0016-1ply-memoized-mcts-and-fast-immutability.md): Memoização de folhas 1-Ply em lote único, reaproveitamento de raiz entre mundos e `ImmutableGameState._from_frozen`.
  - [ADR-0017-vectorized-per-and-training-throughput.md](../adr/ADR-0017-vectorized-per-and-training-throughput.md): `SumTree` vetorizada em NumPy (`set_all`), atualizações reais de TD-error no PER e throughput de treino dinâmico.
  - [ADR-0018-headless-arena-official-swiss-and-league.md](../adr/ADR-0018-headless-arena-official-swiss-and-league.md): Headless Arena com `opp_model`, torneios Suíço oficiais (Buchholz/Sonneborn-Berger, anti-rematch, Byes) e Self-Play League.
  - [ADR-0019-data-driven-sideboard-and-mc-dropout.md](../adr/ADR-0019-data-driven-sideboard-and-mc-dropout.md): Resolução de Sideboard orientada a dados e estimação de incerteza Bayesiana via Monte Carlo Dropout no Value Head.
  - [0020-holistic-performance-and-sim2real-isolation.md](../adr/0020-holistic-performance-and-sim2real-isolation.md): Otimização holística (MC Dropout em backbone único, `SumTree.update_batch`), isolamento multi-tick Sim2Real (`confounded=True`) e hermeticidade de testes.
  - [0021-pointer-network-single-tree-ismcts-cc.md](../adr/0021-pointer-network-single-tree-ismcts-cc.md): Interface `Decision`/`Observation`/`Action`, cabeça Pointer Action-In-Input, Single-Tree IS-MCTS, filtro Classic Constructed e gating SPRT pareado.
  - [0022-rl-pipeline-fidelity-and-audit-fixes.md](../adr/0022-rl-pipeline-fidelity-and-audit-fixes.md): Correções de auditoria de fidelidade RL/Sim2Real (CR 4.4.3f, mascaramento de `opponentHand`, bloqueio multi-carta, remoção de vazamento de `teacher_score`, MC Dropout thread-safe, assimilação crash-safe e ajustes de UI/FE).

## File structure

Single-context layout:

```
/
├── CONTEXT.md
├── docs/adr/
│   ├── ADR-0001-modular-package-decomposition.md
│   ├── ADR-0002-parallel-ismcts-multithreading.md
│   ├── ADR-0003-concurrent-atomic-persistence-file-locks.md (Deprecated)
│   ├── ADR-0004-arsenal-cr315-and-digging-mode.md
│   ├── ADR-0005-setup-templates-vs-git-submodules.md
│   ├── ADR-0006-asymmetric-distillation-mcts-visit-targets.md
│   ├── ADR-0007-card-transformer-and-generic-arena-semantics.md
│   ├── ADR-0008-hybrid-ismcts-concurrency-and-actor-evaluator.md
│   ├── ADR-0009-architecture-rewrite-pydantic-sqlite-immutable-state.md
│   ├── ADR-0010-adaptive-thread-scaling-and-liveness-supervision.md
│   ├── ADR-0011-comprehensive-rules-mechanics-and-arena-tokens.md
│   ├── ADR-0012-causal-dynamic-tuning-and-mcts-per-enhancements.md
│   ├── ADR-0013-shadow-mode-simulator-fidelity.md
│   ├── ADR-0014-zero-copy-state-evaluation-and-dynamic-batching.md
│   ├── ADR-0015-dynamic-go-again-resolver-and-attack-sequencing.md
│   ├── ADR-0016-1ply-memoized-mcts-and-fast-immutability.md
│   ├── ADR-0017-vectorized-per-and-training-throughput.md
│   ├── ADR-0018-headless-arena-official-swiss-and-league.md
│   ├── ADR-0019-data-driven-sideboard-and-mc-dropout.md
│   ├── 0020-holistic-performance-and-sim2real-isolation.md
│   ├── 0021-pointer-network-single-tree-ismcts-cc.md
│   ├── 0022-rl-pipeline-fidelity-and-audit-fixes.md
│   └── 0023-step4-multiplying-ismcts-neural-defense-and-consolidation.md
├── ai/
│   ├── bot_runtime/         ← client, lobby, match tracker, choices, phases
│   ├── policy/              ← attack, defense, pitch, arsenal pruners & engine
│   ├── mcts/                ← node, standard_mcts, world_generator, ismcts
│   ├── training/            ← orchestrator, matchup_engine, process_supervisor
│   ├── hero_strategies/     ← 187 heróis, knapsack_solver, turn_planner, dual_class
├── deck_manager/            ← parser, repository, slugifier, validator
├── stats/                   ← elo, storage, sync, deck_names
└── ui/                      ← dashboard Streamlit decomposto (helpers e tabs/)
```

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in `CONTEXT.md`. Don't drift to synonyms the glossary explicitly avoids in its `_Avoid_` annotations.

If the concept you need isn't in the glossary yet, that's a signal: either you're inventing language the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`).

## Flag ADR conflicts

If your output or refactor proposal contradicts an existing ADR, surface it explicitly rather than silently overriding:

> _Contradicts ADR-NNNN (...), but worth reopening because…_
