# AGENTS.template.md — FaB Talishar AI Engine

Template de diretrizes e regras para agentes de IA. Execute `python scripts/prepare_environment.py` para gerar o `AGENTS.md` local customizado para sua máquina e runtime específico.

## Agent skills

### Issue tracker

Issues are tracked in GitHub Issues on `renan-albino/fab-talishar-ia`. See `docs/agents/issue-tracker.md`.

### Domain docs

Single-context layout: one `CONTEXT.md` at the repo root, ADRs in `docs/adr/`. See `docs/agents/domain.md`.

## Project Rules

### Workspace Conventions

1. **Respeite o `.geminiignore`:** Nunca leia arquivos de logs brutos (`logs/*.log`), backups de partidas ou checkpoints binários de rede neural (`*.pt`).
2. **Foco Cirúrgico:** Realize edições pontuais no arquivo exato alvo usando substituições de bloco. Não reescreva arquivos inteiros.
3. **Decks em `decks/`:** Nunca crie baralhos dentro das pastas do Talishar; use sempre o diretório central `decks/`.
4. **Sincronização de Templates:** Se alterar componentes no frontend (`Talishar-FE/`) ou backend (`Talishar/`), execute o script de exportação configurado no seu ambiente para manter `setup_templates/` atualizado.
5. **Vocabulário:** Use os termos definidos em `CONTEXT.md`. Não invente sinônimos.
6. **Multiagentes & Paralelismo com Subagentes (`.agents/rules/multi_agent_workflow.md`):** Sempre que uma tarefa envolver múltiplas etapas independentes, refatorações em mais de um arquivo/módulo, pesquisas extensas de código, análises comparativas ou testes concorrentes, **SEMPRE distribua a execução utilizando subagentes (`invoke_subagent`)**.
   - Priorize disparar subagentes em paralelo para maximizar a velocidade de entrega e economizar a janela de contexto do agente principal.
   - Atribua papéis especializados estritos (`Codebase Researcher`, `Refactor Specialist`, `Test & Quality Runner`) com **File Ownership Lock** (listas disjuntas de arquivos por subagente para zero colisão) e **Zero Polling** (aguardo reativo sem loops de status).
   - O agente principal atua como orquestrador: planeja a divisão de trabalho, dispara os subagentes em paralelo, aguarda reativamente as notificações de término (sem polling ativo), valida os resultados e consolida a entrega final.
7. **Sincronização Obrigatória de Documentação (Zero Doc Drift — `.agents/rules/documentation_sync.md`):** Toda vez que alterar código, refatorar módulos, criar ferramentas/scripts, adicionar flags de CLI, atualizar modelos ou modificar regras táticas:
   - **SEMPRE compare e atualize proativamente a documentação no diretório `docs/` (incluindo ADRs) e na raiz** (`README.md`, `CONTEXT.md`, `docs/ROADMAP.md`) antes de concluir a resposta ou realizar commit/push. Crie novos arquivos em `docs/` se necessário ou altere os existentes para refletir as mudanças realizadas.
   - Mantenha contadores e métricas (quantidade de testes unitários via `./venv/bin/python -m pytest --collect-only -q`, heróis suportados, cartas no banco) 100% alinhados com o estado real do código.
   - Se introduzir novos conceitos arquiteturais, registre-os imediatamente em `CONTEXT.md` e crie um ADR em `docs/adr/`.
   - Se alterar frontend ou backend, exporte os templates (`./venv/bin/python scripts/prepare_environment.py --export-templates`) e valide que não há drift em `setup_templates/`.
   - Após modificar arquivos de código, atualize o grafo se a ferramenta estiver instalada (`test -x ./venv/bin/graphify && ./venv/bin/graphify update . || true`).
8. **Proibido Grep Cego na Raiz (`grep -r .`) e Otimização de Busca (`.agents/rules/search_guidelines.md`):** Nunca execute buscas recursivas a partir da raiz sem exclusão de diretórios (`grep -rn "termo" .`). Pastas gigantescas (`node_modules/`, `venv/`, `Talishar/Games/`, `build/`, `logs/`, `data/`) causam travamento de processos e estouro de buffer. Se estiver em Windows/PowerShell invocando WSL, nunca passe `|` desprotegido (use múltiplos `-e` no `git grep`).
   - **SEMPRE utilize métodos cirúrgicos:**
     - **`git grep -n "termo"`** (ou múltiplos `-e "A" -e "B"`): Método prioritário ultra-rápido restrito a arquivos versionados.
     - **`./venv/bin/python scripts/fast_search.py "termo" [pasta]`**: Script otimizado com poda automática de pastas pesadas.
     - **Grep direto no subpacote**: `grep -rn "termo" ai/ tests/ scripts/ deck_manager/ stats/ ui/`.
     - **Grep com exclusão obrigatória**: `grep -rn --exclude-dir={node_modules,venv,Talishar,Talishar-FE,logs,data,build,dist,.git,__pycache__} "termo" .`.

### Multi-Agent Workflow

- **Distribuição Proativa:** Não execute tarefas sequenciais longas no processo principal se elas puderem ser paralelizadas. Delegue cada frente independente a um subagente dedicado.
- **Concorrência & File Ownership Lock:** Se houver múltiplos arquivos para refatorar, múltiplos testes para analisar ou múltiplos tópicos de pesquisa, invoque subagentes simultaneamente em uma única chamada de `invoke_subagent` garantindo posse exclusiva de arquivos por subagente.
- **Especialização:** Use o campo `Role` com título claro de trabalho (`Codebase Researcher`, `Refactor Specialist`, `Test & Quality Runner`) e `Prompt` com escopo estrito, arquivos-alvo e critérios de aceitação.
- **Reatividade (Zero Polling):** Não faça loops ou polling de status; a plataforma acorda o agente automaticamente via mensagens quando o subagente finaliza.

### Execução de Comandos (Configurado por scripts/prepare_environment.py)

O script `scripts/prepare_environment.py` detecta automaticamente se seu ambiente é WSL2 ou Linux Nativo e preenche esta seção no seu `AGENTS.md` local com os caminhos corretos:

- **WSL2 (Windows Host):** Comandos executados via `wsl -d <distro> --cd <caminho_linux> ...`
- **Linux Nativo:** Comandos executados diretamente no shell `./venv/bin/python ...`

### Architecture

- O motor de IA é organizado em pacotes modulares em `ai/`:
  - `ai/bot_runtime/`: Runtime do bot (lobby, match tracker, choices, fases de decisão). Fachada raiz: `bot_client.py`.
  - `ai/policy/`: Poda tática (ataque, defesa, pitch, arsenal) e motor de decisão unificado. Fachada: `ai/policy_engine.py`.
  - `ai/mcts/`: Motores MCTS e ISMCTS paralelo multithread (`ThreadPoolExecutor`). Fachada: `ai/mcts/`.
  - `ai/training/`: Orquestrador de treino GPU FP16, supervisor de processos e assimilação pós-partida (`assimilation.py`).
  - `ai/hero_strategies/`: 187 heróis oficiais, `knapsack_solver.py`, `turn_planner.py`, `equipment_evaluator.py`, submódulos por classe e estratégias de classe dupla (`dual_class.py`).
  - `ai/model.py`, `ai/game_simulator.py`, `ai/experience_collector.py`, `ai/equipment_learning.py`, `ai/shadow_mode.py`.
- O gerenciamento de decks vive no pacote `deck_manager/` (fachada raiz: `deck_parser.py`).
- O sistema de ranking e estatísticas vive no pacote `stats/` (recomendações de heróis, ELO e persistência transacional em SQLite3 `data/talishar_stats.db`). Fachada raiz: `stats_manager.py`.
- O dashboard Streamlit é orquestrado por `dashboard.py` delegando para `ui/helpers.py` e `ui/tabs/` (7 abas).
- Patches do Talishar e Talishar-FE ficam em `setup_templates/` e são aplicados por `scripts/prepare_environment.py`.
- Banco de cartas oficial fica em `data/fab_cards_db.json` (extraído por `extract_card_db.py`).
- Testes automatizados usam `./venv/bin/pytest` isolados via `pytest.ini` (615 testes unitários com isolamento hermético em `tests/conftest.py` e monitoramento em `scripts/run_test_health_suite.py`).


### Ponytail Protocol
1. **Always Be Lazy:** The `ponytail` skill is PERMANENTLY ACTIVE for all coding and refactoring tasks in this project.
2. **Strict YAGNI:** Question whether any new abstraction, wrapper, or feature needs to exist at all. Use the standard library before writing custom code. Use native platform features before adding dependencies.
3. **No Boilerplate:** Delete dead code, unused flexibility, and speculative abstractions whenever you encounter them. Never add unrequested interfaces, factories, or configs.
4. **Enforce Shrinking:** Prefer one-liners where appropriate. The shortest working diff is the right solution. Shrink existing logic whenever modifying it.
