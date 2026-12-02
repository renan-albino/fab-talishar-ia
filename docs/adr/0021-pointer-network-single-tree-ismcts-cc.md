# ADR-0021: Arquitetura Pointer Action-In-Input, Single-Tree IS-MCTS, Filtro CC & Gating SPRT Pareado

- **Status:** Aceito e Implementado
- **Data:** 2026-11-22
- **Contexto:** Integração de técnicas de estado da arte dos repositórios `google-deepmind/open_spiel`, `datamllab/rlcard` (DouZero DMC) e `ARVILab/open_alpha_zero`, alinhadas ao treino competitivo com jogadores humanos no formato Classic Constructed (CC) no Talishar.

---

## 1. Contexto e Problema

A auditoria técnica cruzada entre o motor **FaB Talishar AI Engine** e os frameworks **OpenSpiel**, **RLCard / DouZero** e **OpenAlphaZero** revelou seis limitações estruturais que restringiam o teto de aprendizado da rede neural e a qualidade de avaliação tática em partidas reais:

1. **Colisão de Ações no `mode=27` e Divergência Sim2Real vs. Headless**: No protocolo HTTP/PHP do Talishar, todas as cartas jogadas a partir da mão compartilham `mode = 27`, colidindo no mesmo neurônio de saída (`priors[27]`) da cabeça fixa de 32 ações, enquanto o `HeadlessSelfPlayLoop` atribuía `mode = 0..7`.
2. **Desconto Duplo de Dano no `HeadlessSelfPlayLoop`**: `GameSimulator.simulate_attack` já subtraía o dano esperado heurístico de `opponentHealth` antes da transição para a Fase B, na qual `simulate_defense` subtraía o dano do ataque uma segunda vez.
3. **Subutilização do Vetor de Contexto Global (`vec[29:64]` Zerados) e Heróis fora dos Tokens**: Os índices `29..63` do vetor de estado estavam permanentemente zerados, omitindo contagens de mão, deck, cemitério, banish, arsenal e equipamentos do oponente.
4. **Coleta Parcial de Fases no Sim2Real e Risco de Máscara One-Hot Degenerada**: O `phase_decider.py` registrava amostras apenas na Fase M (ataques), ignorando Bloqueio (B), Pitch (P), Reação (A/D/INSTANT) e Arsenal (ARS).
5. **Determinização na Raiz (PIMC) com 1-Ply Estático e Cache por Estado Completo**: A busca anterior criava árvores separadas de profundidade 1 por mundo determinizado e não compartilhava cache entre mundos porque o hash do estado incluía a mão oculta sorteada para o oponente.
6. **Ausência de Gating Estatístico Rigoroso e Diluição em 174 Heróis**: O treino espalhava orçamento computacional entre heróis Young/Blitz/banidos e sobrescrevia checkpoints sem teste sequencial pareado.

---

## 2. Decisões Arquiteturais

### 2.1 Interface Única de Decisão (`ai/env/decision.py` — Padrão RLCard / OpenSpiel)
- Criado o contrato unificado `Observation`, `Action` e `Decision` emitido por `build_observation` e `build_decision` em todas as 5 fases (`M, B, P, D, ARS`) tanto no Talishar quanto no Headless.
- Os 32 tokens da `Observation` incluem explicitamente o **Herói do Jogador (`token_idx=0`)** e o **Herói do Oponente (`token_idx=1`)** com seus embeddings reais de 48 dimensões (`ZONE_HERO`, `OWNER_SELF` / `OWNER_OPP`), seguidos pelas zonas ativas (mão, equipamentos, armas, arsenal, elo ativo, itens/aliados, banish/cemitério) e pelos **últimos 8 eventos públicos (`ZONE_HISTORY_EVENT`)**.
- Cada `Action` aponta diretamente para seu `token_idx` na `Observation` (atribuído via `slot_idx` explícito nos pruners CR, sem heurística de parsing de `uniqueID`) e carrega `teacher_score` para geração da distribuição suave `teacher_policy_distribution()`.

### 2.2 Cabeça Pointer Action-In-Input e Information State Tensor (`ai/model.py` — Padrão DouZero / RLCard DMC)
- Preenchidas todas as 35 dimensões `vec[29:64]` de `extract_state_vector` com o **Information State Público do Oponente e da Combat Chain** (contagens de zonas rivais, defesa de equipamentos e poder de arma do oponente, tokens de arena, flags da `activeChainLink`, intelectos, proporção de cores vistas do oponente, diferencial de fadiga e estatísticas invariantes à permutação da mão).
- Adicionada à `FaBCardTransformerNetwork` a cabeça **Pointer Action-In-Input** (`pointer_action_head`, `encode_observation_tokens`, `forward_pointer` e `evaluate_decision`), que pontua diretamente cada ação legal $a_k \in \{1 \dots K\}$ concatenando o token contextualizado da carta-fonte (`encoded_tokens[:, token_idx]`), o contexto global fundido (`fused`), o embedding do tipo de ação (`action_kind_embedding`) e as 8 features numéricas da ação.
- A softmax opera exclusivamente sobre as $K$ ações legais enumeradas (`sum(probs_k) == 1.0`), eliminando por construção ações ilegais e a colisão do `mode=27`, enquanto preserva 100% de retrocompatibilidade nos métodos legados (`forward`, `predict_state`, `predict_states`).

### 2.3 Single-Tree IS-MCTS com `resample_from_infostate` CC, `availability_count` e Cache por `obs.cache_key()` (`ai/mcts/`)
- Implementado `resample_from_infostate` em `ai/mcts/world_generator.py` fiel ao protocolo real de Classic Constructed (Herói $\to$ Quem Começa $\to$ Equipamentos $\to$ Deck oculto): deduplica cópias já vistas em `opponentDiscard`, `opponentBanish` e `opponentPitch` respeitando o limite do formato (`3` em CC, `1` para lendárias) e realiza **Pitch Stack Tracking** quando o deck rival entra no segundo ciclo (`opponentDeckCount <= len(opponentPitchHistory)`).
- Adicionado `availability_count` em `MCTSNode` (`ai/mcts/node.py`) com fórmula PUCT de Information Set ($\sqrt{N_{\text{avail}}(s, a)} / (1 + N(s, a) + VL)$) conforme `open_spiel/algorithms/is_mcts.cc`.
- Implementado `search_single_tree_ismcts` em `ai/mcts/ismcts.py` operando sobre árvore única com reamostragem de 1 mundo por simulação, transição 2-jogadores com inversão de sinal (`-v` quando o jogador do nó difere do jogador da folha) e cache LRU indexado por `obs.cache_key()` (bytes exatos da entrada visível da rede, garantindo cache hits entre mundos determinizados).

### 2.4 Resolução Única de Dano, Filtro CC, Coaching Contrafactual e Gating SPRT Pareado
- Adicionado `resolve_combat_heuristically: bool = True` em `GameSimulator.simulate_attack` / `simulate_step`: o `HeadlessSelfPlayLoop` passa `resolve_combat_heuristically=False` na declaração do ataque e liquida o dano uma única vez em `GameSimulator.simulate_defense` (inclusive quando o defensor escolhe `pass_priority`).
- Implementado `list_cc_legal_decks()` em `deck_manager/repository.py` filtrando heróis adultos legais em Classic Constructed (excluindo `Young` e `CC_LIVING_LEGENDS_SET`).
- Expandido `ai/bot_runtime/phase_decider.py` para gravar decisões suavizadas com o Professor em todas as 5 fases (`M, B, P, D, ARS`) e adicionado `generate_tactical_coaching_report` em `ai/blunder_reviewer.py` para auditoria pós-partida de erros de jogada ($\Delta Q$ e melhores alternativas) pelo time.
- Conectado o ciclo completo de treino da cabeça Pointer em `GPUTrainingOrchestrator._train_step` (`forward_pointer` com máscara por `act_counts` e KL do professor alinhada em `[0..K-1]`), `MCTSEngine.last_policy_k`, anexo de `Decision` em `HeadlessSelfPlayLoop` e persistência `schema_version=4` no `ReplayBuffer` (`save`/`load` e `sample_batch(return_aux=True)`).
- Criado `scripts/benchmark_sprt.py` (`compute_sprt` e `run_paired_sprt_benchmark`) e integrado ao `GPUTrainingOrchestrator` (`evaluate_and_gate_with_sprt` e snapshots geracionais `gen_{epoch:04d}.pt`), reduzindo o peso de regularização KL do professor ($\lambda_{\text{teacher}}$) apenas mediante aprovação estatística no SPRT.
- Consolidada a higienização e o monitoramento periódico em `scripts/run_test_health_suite.py` (9 estágios com heartbeats em `logs/test_health/`, modo `--no-persist` em `TournamentManager` e isolamento hermético via `FAB_LOGS_DIR`/`FAB_CHECKPOINT_DIR`/`FAB_REPLAY_BUFFER_PATH`).

---

## 3. Consequências

- **Positivas:**
  - Eliminação definitiva da colisão `mode=27` e do bug de duplo dano no Headless.
  - Alinhamento 1:1 entre o que é aprendido em self-play e o que é executado nas 5 fases do Talishar.
  - Memória do `ReplayBuffer` otimizada (~42 MB para 100k amostras de tokens compactos) com perfis `local` (GPU modesta) e `cloud` (GPU contratada).
  - Relatórios contrafactuais claros para treinamento humano e detecção de blunders no Talishar.
- **Mitigação de Riscos:**
  - `create_model` carrega checkpoints anteriores com `strict=False`, preservando o backbone Transformer já treinado.
  - As 174 `HeroStrategy` permanecem ativas permanentemente como filtro de regras oficiais (CR) e Professor regularizador.
  - **Spooling Sim2Real Pointer (2026-12)**: `phase_decider.py` anexa `Sim2RealStep` (tupla de 4 itens com `.decision`/`.policy_k`) e `save_trajectory_file`/`ReplayBuffer.ingest_trajectories` persistem os 10 arrays Pointer (`schema_version=4`) nas trajetórias `.npz`, mantendo compatibilidade com arquivos legados (`has_pointer_data=0`). Antes disso, partidas reais no Talishar chegavam ao buffer com `pointer_samples = 0`.
  - **Shadow Mode — offsets de equipamento (2026-12)**: `predict` resolve `card_id` pelos offsets `GetPlayerCharacter` (16, 32, 48, 64, 80; `CharacterPieces() == 16`) sobre `playerWeapons + playerEquipment`, preserva `act_type="block"` na Fase B (bloco de equipamento sem consumir a mão) e retorna `None` quando o equipamento não é resolvido ou é armadura ativada fora do bloco, eliminando falsas anomalias.
