# Silence 🤫

[![CI](https://github.com/fabriziosalmi/silence/workflows/CI/badge.svg)](https://github.com/fabriziosalmi/silence/actions)
[![codecov](https://codecov.io/gh/fabriziosalmi/silence/branch/main/graph/badge.svg)](https://codecov.io/gh/fabriziosalmi/silence)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**An experimental, multi-level inference router (alpha).**

Silence is a research prototype that routes each query through progressively more
expensive layers — from a deterministic pattern matcher, to lightweight templates, to a
full language model — deciding at each step whether a cheaper layer is confident enough to
answer. It also explores *semantic silence*: treating "not responding yet" as a valid
outcome rather than always producing text.

> ⚠️ **Status: alpha / experimental.** APIs are unstable, several components are early or
> placeholder implementations, and **no benchmarks or performance numbers have been
> published**. Do not use this in production. See [Status](#status) below.

## Concept

The design borrows the idea of "semantic zoom" (as in map or 3D engines): most requests
can be served at a coarse, cheap level, and you only "zoom in" to heavier machinery when
the cheaper levels are not confident. Silence applies this to inference by organising
generation into tiers and routing by a confidence score.

## Architecture

```
query
  │
  ├─ pre-routing guards (entropy / compression / perplexity)  ── may return SILENCED
  │
  ▼
confidence score
  │  ≥ 0.8 ─────────────▶ L0: deterministic (regex / FAQ / templates)
  │  ≥ 0.6 ─────────────▶ L1: Jinja2 templates with slot filling
  │  <  0.6 ────────────▶ L2: small instruct LLM (optional, disabled by default)
```

- **Router** (`silence/core/router.py`) — scores a query and selects a level. Before
  scoring, optional guards (Shannon entropy, zlib compression ratio, and an n-gram
  perplexity check) can short-circuit a query to a `SILENCED` decision.
- **Silence engine** (`silence/core/silence_engine.py`) — maps a confidence (and a simple
  risk heuristic) to one of five states: `YES`, `NO`, `DUNNO`, `PROBABLE`, `WAITING`.
- **Generators** (`silence/core/generators/`) — `L0DeterministicGenerator` (regex + FAQ),
  `L1TemplateGenerator` (Jinja2 templates), and `L2LLMGenerator` (Hugging Face
  `transformers`, defaults to `Qwen2-0.5B-Instruct`, off by default because it needs a
  model download).

## Components in this repository

These modules exist and are covered by unit tests; maturity varies (see Status).

- **Proactive observers** (`silence/proactive/`) — a file watcher, git monitor, cursor
  tracker, execution monitor, and time contextualizer, plus an orchestrator and an
  intent/preemptive-generation layer that aggregate workspace signals.
- **Learning loop** (`silence/learning/`) — logs queries/feedback, extracts query
  patterns (k-means over embeddings), and a distillation engine that (in simulation)
  proposes promoting frequent, high-accuracy patterns to cheaper levels.
- **A/B testing** (`silence/testing/ab_manager.py`) — experiment/variant allocation and
  result recording.
- **Monitoring** (`silence/monitoring/`) — a metrics collector, a Prometheus exporter with
  a `/metrics` endpoint, and an SLO monitor.
- **Resilience** (`silence/resilience/`) — circuit breaker, token-bucket rate limiter, and
  retry-with-backoff helpers.
- **Distributed cache** (`silence/cache/distributed_cache.py`) — a Redis-backed cache with
  client-side sharding.
- **API** (`silence/api/`) — a FastAPI app and a WebSocket handler exposing the router.

## Installation

```bash
git clone https://github.com/fabriziosalmi/silence.git
cd silence

python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

pip install -e ".[dev]"
pre-commit install
```

Note: installing pulls `torch`, `transformers`, and `sentence-transformers`, which are
large. The first `Router()` instantiation downloads a sentence-transformers embedding
model (`all-MiniLM-L6-v2`).

## Quickstart

```python
from silence.core.router import Router
from silence.core.silence_engine import SilenceEngine
from silence.proactive.observers.file_watcher import FileWatcher
from silence.learning.loop import GenerationLevel, LearningLoop

# Route a query. `decision.level` is one of the router's GenerationLevel values:
# L0_DETERMINISTIC / L1_TEMPLATE / L2_LLM, or SILENCED if a pre-routing guard fires.
router = Router()
decision = router.route("How do I reset my password?")
print(decision.level)       # a GenerationLevel value
print(decision.confidence)  # float in [0, 1]
print(decision.reasoning)   # human-readable explanation

# Ask the silence engine what to do at a given confidence
engine = SilenceEngine()
silence = engine.decide(query="delete all files", confidence=0.8)
print(silence.silence_type)        # SilenceType.NO  (risk heuristic blocks it)
print(silence.suggested_actions)

# Observe a directory for file changes (proactive signal source)
watcher = FileWatcher(watch_path="./src")
watcher.register_callback(lambda event: print("changed:", event.file_path))
watcher.start()
# ... watcher.stop() when done

# Log traffic for the learning loop (uses the learning module's own level enum)
loop = LearningLoop()
loop.log_query(
    query_id="q1",
    query="Python list comprehension",
    level_used=GenerationLevel.L1,
    response="[x for x in range(10)]",
    latency_ms=50.0,
    confidence=0.95,
)
```

In this alpha the confidence scorer is a placeholder heuristic, so many inputs route to
`L2`, and the default input guards may return `SILENCED` for text far from their small
built-in corpus. This is expected current behavior, not a tuned system.

For a deeper description of the design, see [ARCHITECTURE.md](ARCHITECTURE.md).

## Status

Silence is an **alpha** research prototype:

- APIs are unstable and may change without notice.
- Some paths are intentionally simple or placeholder (for example, the confidence scorer
  is currently a heuristic rather than a trained model, and the distillation "training"
  step is simulated).
- **No performance benchmarks, cost figures, or accuracy numbers are published.** Any such
  claims elsewhere should be treated as aspirational until measured.
- `mypy --strict` does not yet pass cleanly; it runs as an advisory (non-blocking) CI job.

## Development

```bash
pytest                       # run the test suite
pytest --cov=silence         # with coverage
pytest -m integration        # integration tests (needs a local Redis for cache tests)

ruff check .                 # lint
black --check .              # formatting
bandit -r silence/ -c pyproject.toml   # security scan
mypy silence/ --strict       # type check (advisory)
```

CI (GitHub Actions) runs lint, formatting, security, the test matrix (3.11 / 3.12),
integration tests, and a package build. Type checking and micro-benchmarks run as advisory
(non-blocking) jobs.

## Project structure

```
silence/
├── silence/
│   ├── core/          # router, silence engine, perplexity guard, generators (L0/L1/L2)
│   ├── learning/      # learning loop, pattern extraction, distillation
│   ├── proactive/     # observers, intent prediction, preemptive generation
│   ├── testing/       # A/B testing framework
│   ├── monitoring/    # metrics collector, Prometheus exporter, SLO monitor
│   ├── resilience/    # circuit breaker, rate limiter, retry
│   ├── cache/         # Redis-backed distributed cache
│   └── api/           # FastAPI server + WebSocket
└── tests/             # unit and integration tests
```

## Contributing

Contributions and feedback are welcome. A typical workflow:

1. Create a feature branch.
2. Make your changes.
3. Run `pytest && ruff check . && black --check .`.
4. Open a pull request.

## License

MIT — see [LICENSE](LICENSE).

## Acknowledgments

- Inspired by "semantic zoom" from map and 3D rendering engines.
- Built with [Transformers](https://huggingface.co/transformers),
  [sentence-transformers](https://www.sbert.net/), and
  [Qwen](https://github.com/QwenLM/Qwen) models.
