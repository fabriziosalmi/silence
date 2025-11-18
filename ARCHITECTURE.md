# Silence - Architettura del Sistema

## 🎯 Visione

**Silence** è un sistema di inferenza AI rivoluzionario che applica il concetto di "zoom semantico" (ispirato a Google Maps, Unity, Three.js) al mondo dei Large Language Models. L'obiettivo è creare un'architettura multi-livello che:

1. **Risolve il 99% delle query con sistemi ultra-veloci** (non-LLM o tiny models)
2. **Usa LLM solo per l'1% di casi complessi** (Qwen 0.6B come ceiling)
3. **Si auto-migliora continuamente** tramite distillazione e apprendimento
4. **Gestisce il silenzio come segnale semantico** (sapere quando NON rispondere)
5. **Opera proattivamente** senza trigger esplicito dell'utente

## 🏗️ Principi Architetturali

### 1. Multi-Level Zoom Architecture

Analogamente allo zoom di una mappa, il sistema opera a diversi livelli di "risoluzione":

```
┌─────────────────────────────────────────────────────────┐
│ L0: Deterministic Layer (Dict/Regex/FSM)                │
│ • Latenza: <1ms                                         │
│ • Coverage: ~40-60% query comuni                        │
│ • Costo: Zero compute                                   │
└─────────────────────────────────────────────────────────┘
                        ↓ (se confidence < 0.8)
┌─────────────────────────────────────────────────────────┐
│ L1: Template/Tiny Neural Layer (100K-1M params)         │
│ • Latenza: ~10-50ms                                     │
│ • Coverage: ~30-40% query semi-strutturate              │
│ • Costo: Minimo (distilled models)                      │
└─────────────────────────────────────────────────────────┘
                        ↓ (se confidence < 0.6)
┌─────────────────────────────────────────────────────────┐
│ L2: LLM Layer (Qwen 0.6B)                               │
│ • Latenza: ~100-500ms                                   │
│ • Coverage: ~5-10% query complesse                      │
│ • Costo: Standard inference                             │
└─────────────────────────────────────────────────────────┘
```

### 2. Test-Driven Generative Loop

Ogni output passa attraverso **Quality Gates** che validano:
- Correttezza sintattica
- Semantica (embedding similarity)
- Eseguibilità (se applicabile)
- Performance metrics

Se i test falliscono, il **Mutation Engine** applica perturbazioni creative:
- Modifica parametri (temperatura, top-p)
- Cambia prompt engineering
- Prova livelli diversi
- Combina approcci ibridi

```python
Output → Quality Gates → Pass? → Cache & Return
                       ↓ Fail?
                  Mutation Engine → Regenerate (max N tentativi)
```

### 3. Semantic Silence States

Il sistema riconosce che **il silenzio è un output valido**:

| Silence Type | Significato | Azione |
|--------------|-------------|--------|
| **YES** | Confidence > 0.95, pattern chiaro | Procede automaticamente |
| **NO** | Richiesta pericolosa/fuori scope | Rifiuta silenziosamente |
| **DUNNO** | Incertezza alta (< 0.3) | Escalation o richiesta chiarimenti |
| **PROBABLE** | 0.5-0.8 confidence | Propone top 3 opzioni (80/20) |
| **WAITING** | Pattern incompleto | Osserva senza agire |

### 4. Proactive Inference (Zero-Trigger)

Il sistema **osserva continuamente il contesto** e anticipa le necessità:

```
Workspace Observer → Signal Aggregation → Intent Prediction
        ↓                    ↓                    ↓
   File edits           Multi-modal          Confidence
   Git activity         embeddings              scoring
   Cursor position                               ↓
   Test failures                          Silence Decision
   Time patterns                                  ↓
                                          Proactive Action
```

**Esempio:** Utente apre `test_user.py` e aggiunge test cases → Sistema pre-genera implementation in `user.py` → Quando utente apre il file, suggestion è già pronta (zero latency percepita).

## 🧩 Componenti Principali

### Core Components

#### 1. Router (`core/router.py`)
- **Responsabilità:** Decide quale livello (L0/L1/L2) usare per ogni query
- **Input:** Query + Context embeddings
- **Output:** Level assignment + Confidence score
- **Algoritmo:** 
  - Embedding similarity con cache patterns
  - Confidence thresholding
  - Cost-benefit analysis (latency vs accuracy)

#### 2. Silence Engine (`core/silence_engine.py`)
- **Responsabilità:** Gestisce decisioni di silenzio semantico
- **Input:** Query, Context, Confidence scores
- **Output:** SilenceType (YES/NO/DUNNO/PROBABLE/WAITING)
- **Logica:**
  ```python
  if confidence > 0.95: return SilenceType.YES
  elif confidence < 0.3: return SilenceType.DUNNO
  elif risk_score > threshold: return SilenceType.NO
  elif 0.5 < confidence < 0.8: return SilenceType.PROBABLE
  else: return SilenceType.WAITING
  ```

#### 3. Generator Layers

**L0: Deterministic Generator** (`core/generators/l0_deterministic.py`)
- Trie-based pattern matching
- Regex rules
- Dictionary lookup
- Template filling (slot-based)

**L1: Template/Tiny Model** (`core/generators/l1_template.py`)
- Tiny neural nets (100K-1M params)
- Advanced templating con logic
- Distilled knowledge da L2

**L2: LLM Generator** (`core/generators/l2_llm.py`)
- Qwen 0.6B inference
- Speculative decoding
- Self-consistency checking

### Quality & Evolution

#### 4. Quality Gates (`quality/gates.py`)
Test suite automatica per validare output:
- **Syntax Validator:** Parser-based correctness
- **Semantic Validator:** Embedding similarity > threshold
- **Execution Validator:** Runs code/script, checks success
- **Performance Validator:** Latency, memory bounds
- **User Feedback Validator:** Historical satisfaction scores

#### 5. Mutation Engine (`evolution/mutation_engine.py`)
Applica perturbazioni creative quando quality gates falliscono:

```python
class MutationType(Enum):
    PARAMETRIC = "temp_top_p_adjustment"
    PROMPT_ENGINEERING = "rephrase_add_examples"
    LEVEL_SWITCH = "try_different_layer"
    HYBRID = "combine_multiple_approaches"
    CREATIVE = "paraphrase_decompose"
```

Strategia: Esplora spazio delle soluzioni con **Simulated Annealing** o **Genetic Algorithms**.

#### 6. Learning Loop (`evolution/learning_loop.py`)
- Traccia mutazioni vincenti
- Distilla pattern verso livelli più bassi
- Aggiorna routing policy
- Auto-genera nuove regole deterministiche

### Proactive System

#### 7. Workspace Observers (`proactive/observers/`)
Monitoraggio continuo multi-source:
- **FileWatcher:** Detecta edit, creazione, cancellazione files
- **GitMonitor:** Commits, branch switch, merge conflicts
- **CursorTracker:** Posizione cursore, selezioni, focus
- **ExecutionMonitor:** Test runs, build output, runtime errors
- **TimeContextualizer:** Pattern temporali, workflow ritmi

#### 8. Intent Predictor (`proactive/intent_predictor.py`)
- **Input:** Multi-modal context signals
- **Model:** Tiny classifier (L0) trained su historical patterns
- **Output:** Predicted user intent + Confidence
- **Features:**
  - Sequence of recent actions (LSTM-like)
  - File graph topology
  - Temporal patterns
  - User-specific habits (personalization)

#### 9. Context Aggregator (`proactive/context_aggregator.py`)
Fonde segnali da multiple sources:
```python
context = {
    'files': recent_file_activity(window=5min),
    'edits': editing_pattern_vector(),
    'git': git_state_snapshot(),
    'execution': last_test_results(),
    'cursor': attention_heatmap(),
    'time': temporal_context()
}
```

#### 10. Preemptive Generator (`proactive/preemptive_generator.py`)
Genera output **prima** del trigger esplicito:
- Background inference su predicted intents
- Cache speculativo di probabili richieste
- Warm-up di modelli necessari

### Memory & Caching

#### 11. Evolutionary Cache (`memory/cache.py`)
Cache multi-livello intelligente:

```
L0: Trie di pattern esatti (FAQ, comandi comuni)
    ├─ O(k) lookup, k = lunghezza query
    └─ Hit rate: ~30-40%

L1: LRU Cache con embeddings
    ├─ ANN search (HNSW) per similarity
    └─ Hit rate: ~20-30%

L2: Query hash → Qwen output
    ├─ Exact match cache
    └─ Hit rate: ~10-20%
```

**Evoluzione:** Cache promuove entry vincenti da L2→L1→L0 tramite distillazione.

#### 12. Pattern Memory (`memory/pattern_memory.py`)
Storico dei pattern utente:
- Frequent query clusters (K-means)
- Workflow sequences (Markov chains)
- Success/failure history
- A/B test results

#### 13. Distillation Engine (`memory/distillation.py`)
Comprime conoscenza da livelli alti verso bassi:

```python
# Esempio: Distillazione L2 → L1
1. Raccogli 10K query risolte da L2
2. Cluster con K-means su embeddings
3. Per ogni cluster:
   - Train tiny model (100K params) su quel cluster
   - Validate accuracy > 90% vs L2
   - Se pass → deploy come L1 specialist
4. Router impara a dirigere query cluster → L1 specialist
```

## 🔄 Flussi Principali

### Flusso 1: Query Processing (Reactive)

```
User Query
    ↓
Router (embedding + confidence scoring)
    ↓
├─ L0 (dict/regex) → Output → Quality Gates → Pass? → Return
│                                            ↓ Fail?
│                                      Mutation → Retry
│
├─ L1 (tiny model) → Output → Quality Gates → Pass? → Return
│                                            ↓ Fail?
│                                      Mutation → Retry
│
└─ L2 (Qwen 0.6B) → Output → Quality Gates → Pass? → Return
                                             ↓ Fail?
                                       Mutation → Retry
                                             ↓ Max retries?
                                       Human Escalation
```

### Flusso 2: Proactive Inference (Zero-Trigger)

```
Background Daemon (loop infinito)
    ↓
Observers raccolgono segnali
    ├─ File activity
    ├─ Git state
    ├─ Cursor position
    ├─ Execution results
    └─ Time context
    ↓
Context Aggregator fonde segnali
    ↓
Intent Predictor (tiny model L0)
    ↓
Confidence scoring
    ↓
Silence Decision Tree
    ├─ > 0.95 → YES silence → Preemptive action
    ├─ 0.5-0.8 → PROBABLE silence → Suggest top 3
    ├─ < 0.3 → DUNNO silence → Wait for clarification
    ├─ Risk high → NO silence → Block & log
    └─ Pattern incomplete → WAITING silence → Continue observing
```

### Flusso 3: Learning & Evolution

```
Production Traffic
    ↓
Log: Query, Level used, Latency, Accuracy, User feedback
    ↓
Batch Analysis (ogni N queries o ogni T tempo)
    ↓
Identify top 20% frequent patterns
    ↓
Distillation Pipeline:
    ├─ L2 successes → Train L1 specialists
    ├─ L1 patterns → Extract L0 rules (regex, templates)
    └─ Update Router weights
    ↓
A/B Testing:
    ├─ Deploy new L0/L1 variants
    ├─ Compare metrics vs baseline
    └─ Promote winners, deprecate losers
    ↓
Cache Update:
    └─ Successful patterns → Cache con TTL e priority scoring
```

### Flusso 4: Quality-Driven Regeneration

```
Generator produce Output
    ↓
Quality Gate Suite:
    ├─ Syntax check → Pass/Fail
    ├─ Semantic similarity → Pass/Fail
    ├─ Execution test → Pass/Fail
    └─ Performance check → Pass/Fail
    ↓
All Pass? → Cache + Return
    ↓ Any Fail?
Mutation Engine seleziona strategia:
    ├─ Parametric mutation (temp ±0.2)
    ├─ Prompt engineering (add examples)
    ├─ Level switch (L0→L1→L2)
    ├─ Hybrid approach (combine outputs)
    └─ Creative perturbation (rephrase query)
    ↓
Regenerate con mutazione
    ↓
Retry Quality Gates (max N attempts)
    ↓
Success? → Learn from mutation (update policy)
Failure? → Escalate or return best effort + warning
```

## 🛠️ Stack Tecnologico

### Core Infrastructure
- **Python 3.11+**: Base language
- **FastAPI**: API layer (se serve esposizione REST)
- **asyncio**: Async processing per proactive daemon

### ML/AI
- **Transformers (Hugging Face)**: Qwen 0.6B loading
- **sentence-transformers**: Embeddings veloci (all-MiniLM)
- **ONNX Runtime**: Ottimizzazione inference tiny models
- **scikit-learn**: Clustering, distillation prep
- **PyTorch**: Training tiny models L1

### Storage & Caching
- **Redis**: Cache distribuito con LRU + TTL
- **SQLite**: Storico pattern, metrics
- **HNSW (hnswlib)**: ANN search per embedding cache
- **pygtrie**: Trie implementation per L0

### Quality & Testing
- **pytest**: Test framework
- **hypothesis**: Property-based testing
- **pytest-benchmark**: Performance testing
- **coverage.py**: Code coverage

### Code Quality
- **ruff**: Linting ultra-veloce
- **black**: Code formatting
- **mypy**: Type checking statico
- **bandit**: Security scanning

### Monitoring & Observability
- **mlflow**: Experiment tracking
- **prometheus**: Metrics collection
- **grafana**: Dashboard
- **structlog**: Structured logging

### CI/CD
- **GitHub Actions**: Pipeline automation
- **pre-commit**: Git hooks per quality
- **semantic-release**: Versioning automatico

## 📊 Metriche di Successo

### Performance Metrics
- **P50/P95/P99 Latency**: Distribuzione latenza end-to-end
- **Throughput**: Query/secondo
- **Cache Hit Rate**: % query risolte senza compute

### Quality Metrics
- **Accuracy**: % output corretti vs ground truth
- **User Satisfaction**: Feedback esplicito + implicit (accept rate)
- **Regression Rate**: % casi precedentemente corretti ora errati

### Cost Metrics
- **Compute Cost**: $/1M tokens (equivalente)
- **Level Distribution**: % query per livello (L0/L1/L2)
- **Cache Growth**: Dimensione cache nel tempo

### Evolution Metrics
- **Distillation Success Rate**: % pattern distillati correttamente
- **Learning Velocity**: Tempo per pattern → L0 rule
- **A/B Test Win Rate**: % nuove varianti che superano baseline

### Proactive Metrics
- **Intent Prediction Accuracy**: % intent corretti
- **Proactive Success Rate**: % azioni proattive accettate
- **Latency Reduction**: Latency saved tramite pre-generation

## 🔒 Considerazioni di Sicurezza

1. **Input Validation**: Sanitization di tutte le query
2. **Sandbox Execution**: Code execution in container isolati
3. **Rate Limiting**: Protezione da abuse
4. **Output Filtering**: No PII, credentials, secrets leak
5. **Audit Logging**: Tracciabilità completa delle decisioni
6. **NO Silence Protection**: Richieste pericolose bloccate silenziosamente

## 🚀 Scalabilità

### Horizontal Scaling
- Router stateless (load balancing semplice)
- Cache distribuito (Redis Cluster)
- Observer pool parallelizzato

### Vertical Optimization
- Model quantization (int8/int4)
- ONNX compilation
- GPU acceleration per L2 (se disponibile)

### Edge Deployment
- L0/L1 possono girare on-device
- L2 su cloud con fallback
- Offline mode con cache preloading

## 📈 Roadmap Evolutiva

### Phase 1: Foundation (MVP)
- L0, L1, L2 generators
- Basic router con confidence scoring
- Quality gates + mutation engine
- File watcher proactive observer
- Test suite completa

### Phase 2: Intelligence
- Distillation pipeline automatica
- A/B testing framework
- Advanced silence logic
- Multi-observer proactive system
- Learning loop con auto-optimization

### Phase 3: Scale
- Distributed cache
- Multi-user personalization
- Edge deployment
- Advanced metrics dashboard
- Production hardening

### Phase 4: Innovation
- Multi-modal inputs (code + docs + tests)
- Cross-project learning
- Collaborative filtering
- Self-supervised continuous learning
- Meta-learning per domain adaptation

---

**Nota:** Questa architettura è volutamente ambiziosa. L'implementazione seguirà approccio incrementale (vedi `PROGRESS.md`) con validazione continua ad ogni step.
