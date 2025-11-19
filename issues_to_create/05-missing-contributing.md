---
title: "Documentation: Create Missing CONTRIBUTING.md File"
labels: ["documentation", "enhancement", "good-first-issue"]
---

## Description
The README.md references a CONTRIBUTING.md file at line 198, but this file doesn't exist in the repository.

## Impact
- Broken link in documentation
- Missing guidance for potential contributors
- Reduced contributor confidence

## Recommended Content

Create `CONTRIBUTING.md` with the following sections:

### 1. Code of Conduct
- Expected behavior
- Unacceptable behavior
- Enforcement

### 2. Development Setup
```markdown
## Development Setup

1. Clone the repository
   ```bash
   git clone https://github.com/fabriziosalmi/silence.git
   cd silence
   ```

2. Create virtual environment
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. Install dependencies
   ```bash
   pip install -e ".[dev]"
   ```

4. Setup pre-commit hooks
   ```bash
   pre-commit install
   ```
```

### 3. Running Tests
```markdown
## Running Tests

- All tests: `pytest`
- With coverage: `pytest --cov=silence --cov-report=html`
- Specific categories: `pytest -m unit` or `pytest -m integration`
- Benchmarks: `pytest --benchmark-only`
```

### 4. Code Style
```markdown
## Code Style

- **Formatting:** Use `black` (line length 100)
- **Linting:** Use `ruff check .`
- **Type Checking:** Use `mypy silence/`
- **Security:** Use `bandit -r silence/`

All checks run automatically via pre-commit hooks.
```

### 5. Pull Request Process
```markdown
## Pull Request Process

1. Create a feature branch: `git checkout -b feature/amazing-feature`
2. Make your changes
3. Add tests for new functionality
4. Run tests and linters: `pytest && ruff check . && black . && mypy silence/`
5. Commit using conventional commits: `git commit -m "feat: add amazing feature"`
6. Push and create PR: `git push origin feature/amazing-feature`
7. Wait for CI checks and code review
```

### 6. Commit Message Convention
- Use conventional commits format
- Examples: `feat:`, `fix:`, `docs:`, `test:`, `refactor:`

## Reference
Example CONTRIBUTING.md files:
- https://github.com/github/docs/blob/main/CONTRIBUTING.md
- https://github.com/atom/atom/blob/master/CONTRIBUTING.md
