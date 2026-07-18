# Silence 🤫

[![CI](https://github.com/fabriziosalmi/silence/workflows/CI/badge.svg)](https://github.com/fabriziosalmi/silence/actions)
[![codecov](https://codecov.io/gh/fabriziosalmi/silence/branch/main/graph/badge.svg)](https://codecov.io/gh/fabriziosalmi/silence)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**Multi-level AI inference system with semantic zoom and proactive intelligence**

Silence applies the concept of "semantic zoom" (inspired by Google Maps, Unity, Three.js) to Large Language Models, creating a revolutionary multi-tiered inference architecture that resolves 99% of queries with ultra-fast systems while reserving expensive models for only the most complex cases.

## 🎯 Key Features

- **Multi-Level Zoom Architecture**: Automatically routes queries through L0 (deterministic), L1 (tiny models), or L2 (LLM) based on complexity
- **Semantic Silence**: Understands when NOT responding is the best response (YES/NO/DUNNO/PROBABLE/WAITING states)
- **Proactive Inference**: Anticipates user needs by observing workspace context—zero trigger latency
- **Test-Driven Generation**: Quality gates validate all outputs with automatic regeneration on failure
- **Self-Improving**: Continuously distills knowledge from complex to simple layers
- **10-100x Cost Reduction**: Compared to pure LLM inference

## 🚀 Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/fabriziosalmi/silence.git
cd silence

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -e ".[dev]"

# Setup pre-commit hooks
pre-commit install
```

### Basic Usage

```python
from silence.core.router import Router
from silence.core.silence_engine import SilenceEngine
from silence.proactive.file_watcher import FileWatcher
from silence.learning.loop import LearningLoop

# Initialize router
router = Router()

# Route a query
decision = router.route("How do I convert a list to a set in Python?")
print(f"Level: {decision.level}")
print(f"Confidence: {decision.confidence}")

# Check silence decision
silence_engine = SilenceEngine()
silence = silence_engine.decide(
    query="delete all files",
    confidence=0.8
)
print(f"Silence Type: {silence.silence_type}")

# Proactive file monitoring
watcher = FileWatcher(watch_path="./src")
watcher.start()

# Learning from feedback
loop = LearningLoop()
loop.log_query(
    query_id="q1",
    query="Python list comprehension",
    level_used=GenerationLevel.L1,
    response="[x for x in range(10)]",
    latency_ms=50.0,
    confidence=0.95
)
```

## 📊 Architecture

Silence uses a hierarchical architecture inspired by map zoom levels:

```
L0: Deterministic (dict/regex/FSM)
    ↓ confidence < 0.8
L1: Template/Tiny Models (100K-1M params)
    ↓ confidence < 0.6
L2: LLM (Qwen 0.6B)
```

For detailed architecture documentation, see [ARCHITECTURE.md](ARCHITECTURE.md).

## 🧪 Development

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=silence --cov-report=html

# Run specific test categories
pytest -m unit
pytest -m integration
pytest -m benchmark

# Run benchmarks only
pytest --benchmark-only
```

### Code Quality

```bash
# Linting
ruff check .

# Formatting
black .

# Type checking
mypy silence/

# Security scan
bandit -r silence/
```

### Project Structure

```
silence/
├── silence/              # Main package
│   ├── core/            # Core components (router, silence engine)
│   ├── learning/        # Learning loop, pattern extraction, distillation
│   ├── proactive/       # Proactive inference (observers, predictors, generators)
│   ├── testing/         # A/B testing and experimentation framework
│   └── quality/         # Quality gates and metrics
├── tests/               # Test suite (145 tests, 84% coverage)
├── docs/                # Documentation
└── examples/            # Usage examples
```

## 📈 Roadmap

See [PROGRESS.md](PROGRESS.md) for detailed development roadmap with checkboxes.

### Phase 1: MVP Foundation ✅
- [x] Core router and silence engine
- [x] Basic quality gates
- [x] Test infrastructure
- [x] CI/CD pipeline

### Phase 2: Intelligence ✅
- [x] Distillation pipeline (DistillationEngine - 85% coverage)
- [x] Proactive observers (FileWatcher, IntentPredictor, ContextAggregator - 84-98% coverage)
- [x] A/B testing framework (ABTestManager - 83% coverage)
- [x] Learning loop (LearningLoop, PatternExtractor - 78-89% coverage)
- [x] Preemptive generation (PreemptiveGenerator - 98% coverage)
- [x] Integration tests (9 end-to-end workflow tests)

### Phase 3: Scale & Production ✅
- [x] Distributed cache (DistributedCache with Redis - 83% coverage)
  - [x] Client-side sharding with consistent hashing
  - [x] Multi-node support with health monitoring
  - [x] Atomic operations and TTL-based eviction
- [x] Multi-observer proactive system
  - [x] 5 observers: File, Git, Cursor, Execution, Time
  - [x] ObserverOrchestrator for unified context aggregation
  - [x] Activity level detection and proactive suggestions
- [x] Advanced monitoring (Prometheus/SLO)
  - [x] MetricsCollector with counter/gauge/histogram support
  - [x] PrometheusExporter with /metrics HTTP endpoint
  - [x] SLOMonitor for latency/availability/error rate tracking
- [x] Production hardening
  - [x] Circuit breakers for fault tolerance
  - [x] Rate limiting (token bucket)
  - [x] Retry with exponential backoff
- [x] API layer
  - [x] FastAPI server with REST endpoints
  - [x] WebSocket streaming support
  - [x] OpenAPI documentation
- [x] Deployment
  - [x] Docker + docker-compose
  - [x] Kubernetes manifests
  - [x] CI/CD pipeline with staging/production

### Phase 4: Future Enhancements
- [ ] Model quantization and optimization
- [ ] Advanced authentication (OAuth, JWT)
- [ ] Multi-modal inputs
- [ ] Cross-project learning

## 🤝 Contributing

We welcome contributions! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

### Development Workflow

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Run tests and linting (`pytest && ruff check .`)
5. Commit your changes (`git commit -m 'feat: add amazing feature'`)
6. Push to the branch (`git push origin feature/amazing-feature`)
7. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- Inspired by Google Maps zoom architecture
- Built with [Transformers](https://huggingface.co/transformers), [sentence-transformers](https://www.sbert.net/)
- Powered by [Qwen](https://github.com/QwenLM/Qwen) models

## 📧 Contact

- GitHub Issues: [https://github.com/fabriziosalmi/silence/issues](https://github.com/fabriziosalmi/silence/issues)
- Discussions: [https://github.com/fabriziosalmi/silence/discussions](https://github.com/fabriziosalmi/silence/discussions)

---

**Silence**: Sometimes the best answer is knowing when to wait. 🤫
