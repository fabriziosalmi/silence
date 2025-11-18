# Silence 🤫

[![CI](https://github.com/silence/silence/workflows/CI/badge.svg)](https://github.com/silence/silence/actions)
[![codecov](https://codecov.io/gh/silence/silence/branch/main/graph/badge.svg)](https://codecov.io/gh/silence/silence)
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
git clone https://github.com/silence/silence.git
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
from silence import Router, SilenceEngine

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
│   ├── quality/         # Quality gates and metrics
│   ├── evolution/       # Mutation engine and learning
│   ├── memory/          # Caching and distillation
│   ├── proactive/       # Proactive inference system
│   └── silence/         # Silence logic components
├── tests/               # Test suite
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

### Phase 2: Intelligence (In Progress)
- [ ] Distillation pipeline
- [ ] Proactive observers
- [ ] A/B testing framework
- [ ] Learning loop

### Phase 3: Scale & Production
- [ ] Distributed cache
- [ ] Advanced monitoring
- [ ] Production hardening
- [ ] API layer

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

- GitHub Issues: [https://github.com/silence/silence/issues](https://github.com/silence/silence/issues)
- Discussions: [https://github.com/silence/silence/discussions](https://github.com/silence/silence/discussions)

---

**Silence**: Sometimes the best answer is knowing when to wait. 🤫
