# ADR-0022: Fidelidade do Pipeline RL, Sim2Real, Concorrência e Higiene de Auditoria

- **Status:** Aceito e Implementado
- **Data:** 2026-12-19
- **Contexto:** Correções estruturais verificadas na auditoria do pipeline de Reinforcement Learning, `HeadlessSelfPlayLoop`, cabeça Pointer Action-In-Input, `Single-Tree IS-MCTS`, `Assimilação Pós-Partida`, `Dynamic Rule Tuner` e camada de UI (`Dashboard` e `Talishar-FE`).

---

## 1. Contexto e Problemas Auditados

A auditoria técnica ponta a ponta identificou desvios silenciosos que comprometiam a fidelidade de treino e a estabilidade concorrente:

1. **Perda de `_hero_int` em Sim2Real e Risco de Perda/Deadlock na Assimilação**: Trajetórias reais perdiam o identificador de herói na ingestão e `ai/training/assimilation.py` removia arquivos de trajetória antes da persistência segura, além de aninhar `file_lock` sobre o mesmo recurso.
2. **Desvios de Regras no `HeadlessSelfPlayLoop`**: Compra simultânea de ambos os jogadores no End of Turn Step fora do Turno 0 (violando CR 4.4.3f), vazamento da mão real do oponente (`opponentHand`) na observação, bloqueio de Phase B limitado a uma única carta e gerador aleatório global compartilhado entre threads.
3. **Vazamento de `teacher_score` na Entrada e KL Uniforme Degenerada**: `act_features[7]` expunha o score do Professor diretamente como feature de entrada da cabeça Pointer, e `teacher_policy_distribution()` emitia distribuição uniforme ruidosa quando todos os scores eram iguais.
4. **Concorrência, Precisão Numérica e Tuning/UI**: MC Dropout mutando estado global do módulo em threads concorrentes, acesso não sincronizado ao cache de observações no IS-MCTS, operações `float16` sem `.float()` no gradiente/loss, `playerResources` mutável em `def_state`, query de taxa de vitória incorreta no `Dynamic Rule Tuner`, annealing de $\beta$ no PER desconectado de `epoch_ratio`, Golden Puzzles desatualizados e inconsistências de renderização/segurança no `Dashboard` e `Talishar-FE`.

---

## 2. Decisões e Correções Implementadas

### 2.1 Persistência Sim2Real e Assimilação Pós-Partida Crash-Safe
- Preservado `_hero_int` ponta a ponta nas trajetórias Sim2Real ingeridas no `ReplayBuffer`.
- Atualizado `ai/training/assimilation.py` com `save_before_delete=True` (garantindo persistência atômica do buffer antes da remoção de `traj_*.npz`) e removida a aquisição aninhada de `file_lock` que causava deadlock.

### 2.2 Fidelidade do `HeadlessSelfPlayLoop` às Comprehensive Rules
- Aplicada a regra **CR 4.4.3f** no End of Turn Step: apenas o jogador do turno compra até o **Intelecto**, preservando a exceção oficial do Turno 0 (quando ambos os jogadores compram).
- Mascarada `opponentHand` na construção da `Observation` para impedir vazamento de informação oculta.
- Implementado bloqueio iterativo multi-carta na Phase B respeitando restrições de **Dominate** (CR 7.4.2a), **Overpower** (CR 7.4.2b) e guardas de equipamento.
- Substituído RNG global por RNG local por thread/partida para determinismo concorrente.
- Corrigida remoção de cartas da mão/arsenal/banish/pitch em `GameSimulator` (`_resolve_action_index` com checagem explícita `is not None` para `card_idx`/`card_index`/`slot_idx`/`idx` incluindo índice `0`, e `_card_matches_name` case-insensitive) e limite de turnos em `HeadlessSelfPlayLoop` baseado em `turn_swaps < 120` com guarda de ações por turno (`turn_actions < 20`), erradicando loops de Go Again e derrubando empates de ~37% para 0% no SPRT (`32W–0L–0D`, `100%` vs. modelo aleatório).

### 2.3 Eliminação de Vazamento de Entrada e KL Degenerada na Cabeça Pointer
- Zerado `act_features[7] = 0.0` na cabeça Pointer Action-In-Input para eliminar vazamento do `teacher_score` como feature de entrada.
- Ajustado `teacher_policy_distribution()` para retornar vetor de zeros quando todos os scores do Professor são iguais, suprimindo regularização KL uniforme degenerada durante o `_train_step`.

### 2.4 Concorrência, Estabilidade Numérica, Tuning, Puzzles e UI/Talishar-FE
- **MC Dropout Thread-Safe**: Substituído `train()`/`eval()` mutável por `F.dropout(..., training=True)` funcional sobre `encode_observation_tokens` na cabeça Pointer.
- **IS-MCTS & Simulador**: Adicionado `_obs_cache_lock` para proteção concorrente do cache de observações, cast `.float()` explícito sobre tensores `float16` e imutabilidade de `playerResources` como tupla em `def_state`.
- **Tuning, PER & Golden Puzzles**: Corrigida a query SQL de winrate em `ai/dynamic_rule_tuner.py`, conectado o annealing de $\beta$ do PER a `epoch_ratio` e atualizados os **Golden Puzzles** para execução viva contra o motor atual.
- **UI & Frontend**: Corrigidos `ChessAdvantageTracker.tsx` (`setup_templates/`), `chat_badges.py`, atualização parcial via `@st.fragment`, popovers de confirmação em ações destrutivas e sanitização com `html.escape` no `Dashboard` Streamlit.

---

## 3. Consequências e Ação Operacional Obrigatória

- **Reset do `ReplayBuffer` pré-correção**: Dados coletados antes desta ADR contêm `act_features[7]` populado com `teacher_score`, observações com `opponentHand` não mascarado e compras incorretas de fim de turno. Antes de iniciar o próximo ciclo de treino, execute:
  ```bash
  ./venv/bin/python scripts/manage_state.py --clean-training
  ```
- **Regressão Coberta**: Cobertura consolidada na suíte `pytest` (628 testes unitários, incluindo `tests/test_audit_regressions.py`).
