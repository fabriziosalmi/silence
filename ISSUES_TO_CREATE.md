# GitHub Issues to Create

This document contains 10 issues/improvements identified through automated analysis of the Silence codebase. Each issue is tagged with appropriate labels and priority.

## Issue 1: Security - Fix Jinja2 XSS Vulnerability in L1 Template Generator

**Labels:** `security`, `bug`, `high-priority`
**File:** `silence/core/generators/l1_template.py:33`

### Description
The L1 Template Generator uses Jinja2 with `autoescape=False`, which can lead to XSS (Cross-Site Scripting) vulnerabilities when rendering templates with user-provided data.

### Security Impact
- **Severity:** HIGH
- **CWE-94:** Code Injection
- Can allow arbitrary code execution through template injection

### Recommendation
Change line 33 from:
```python
self._env = Environment(autoescape=False)
```
to:
```python
self._env = Environment(autoescape=True)
# Or use select_autoescape for more control
self._env = Environment(autoescape=select_autoescape(['html', 'xml']))
```

### Reference
- Bandit Issue B701
- https://bandit.readthedocs.io/en/1.9.1/plugins/b701_jinja2_autoescape_false.html

---

## Issue 2: Security - Replace MD5 Hash with Secure Alternative in Distributed Cache

**Labels:** `security`, `enhancement`, `high-priority`
**File:** `silence/cache/distributed_cache.py:144`

### Description
The distributed cache uses MD5 for consistent hashing. While MD5 is acceptable for non-cryptographic purposes like consistent hashing, Bandit flags it as a security concern and modern alternatives are available.

### Security Impact
- **Severity:** HIGH (flagged by Bandit)
- **CWE-327:** Use of Broken or Risky Cryptographic Algorithm
- For consistent hashing, MD5 is acceptable but can be replaced with modern alternatives

### Recommendation
Option 1 - Mark as non-security usage:
```python
hash_value = int(hashlib.md5(key.encode(), usedforsecurity=False).hexdigest(), 16)
```

Option 2 - Use xxhash or similar fast non-cryptographic hash:
```python
import xxhash
hash_value = xxhash.xxh64(key.encode()).intdigest()
```

### Reference
- Bandit Issue B324
- https://bandit.readthedocs.io/en/1.9.1/plugins/b324_hashlib.html

---

## Issue 3: Security - Fix Hardcoded Bind to All Interfaces in API Server

**Labels:** `security`, `enhancement`, `medium-priority`
**File:** `silence/api/server.py:226`

### Description
The API server binds to `0.0.0.0` which exposes it to all network interfaces. This is a security concern in production environments.

### Security Impact
- **Severity:** MEDIUM
- **CWE-605:** Multiple Binds to the Same Port
- Unnecessary network exposure

### Recommendation
Make the host binding configurable via environment variables:
```python
import os

if __name__ == "__main__":
    app = create_app()
    host = os.getenv("API_HOST", "127.0.0.1")  # Default to localhost
    port = int(os.getenv("API_PORT", "8000"))
    uvicorn.run(app, host=host, port=port)
```

In Docker/production, explicitly set `API_HOST=0.0.0.0` via environment variables.

### Reference
- Bandit Issue B104
- https://bandit.readthedocs.io/en/1.9.1/plugins/b104_hardcoded_bind_all_interfaces.html

---

## Issue 4: Security - Pin HuggingFace Model Revisions in L2 LLM Generator

**Labels:** `security`, `enhancement`, `medium-priority`
**File:** `silence/core/generators/l2_llm.py:74,84,92`

### Description
Three calls to `from_pretrained()` in the L2 LLM generator download models without pinning specific revisions. This can lead to unexpected behavior if models are updated.

### Security Impact
- **Severity:** MEDIUM
- **CWE-494:** Download of Code Without Integrity Check
- Models could be updated maliciously or unintentionally breaking functionality

### Recommendation
Pin model revisions for reproducibility and security:
```python
self.tokenizer = AutoTokenizer.from_pretrained(
    model_name, 
    trust_remote_code=True,
    revision="a1b2c3d4..."  # Specify exact commit hash
)

self.model = AutoModelForCausalLM.from_pretrained(
    model_name,
    trust_remote_code=True,
    revision="a1b2c3d4..."  # Specify exact commit hash
)
```

### Reference
- Bandit Issue B615
- https://bandit.readthedocs.io/en/1.9.1/plugins/b615_huggingface_unsafe_download.html

---

## Issue 5: Documentation - Create Missing CONTRIBUTING.md File

**Labels:** `documentation`, `enhancement`, `good-first-issue`

### Description
The README.md references a CONTRIBUTING.md file at line 198, but this file doesn't exist in the repository.

### Impact
- Confusing for potential contributors
- Broken link in documentation

### Recommendation
Create `CONTRIBUTING.md` with:
- Code of conduct
- Development setup instructions
- Testing guidelines
- Pull request process
- Code style requirements
- Commit message conventions

### Example Template
```markdown
# Contributing to Silence

## Development Setup
1. Clone the repository
2. Create a virtual environment
3. Install dev dependencies: `pip install -e ".[dev]"`
4. Install pre-commit hooks: `pre-commit install`

## Running Tests
- All tests: `pytest`
- With coverage: `pytest --cov=silence`
- Specific markers: `pytest -m unit`

## Code Style
- Use `black` for formatting
- Use `ruff` for linting
- Follow type hints with `mypy`

## Pull Request Process
1. Create a feature branch
2. Make your changes
3. Add tests for new functionality
4. Run all tests and linters
5. Submit PR with clear description
```

---

## Issue 6: Build - Create Missing requirements.txt File

**Labels:** `bug`, `build`, `medium-priority`

### Description
The Dockerfile references `requirements.txt` and `requirements-dev.txt` at lines 14-15, but these files don't exist. The project uses `pyproject.toml` for dependency management.

### Impact
- Docker build will fail
- Inconsistency between documented setup and actual implementation

### Recommendation
Option 1 - Generate requirements files:
```bash
pip install pip-tools
pip-compile pyproject.toml -o requirements.txt
pip-compile --extra dev pyproject.toml -o requirements-dev.txt
```

Option 2 - Update Dockerfile to use pyproject.toml directly:
```dockerfile
# Copy requirements
COPY pyproject.toml ./

# Install Python dependencies
RUN pip install --no-cache-dir -e .
```

---

## Issue 7: Feature - Implement Missing CLI Module

**Labels:** `enhancement`, `feature`, `medium-priority`

### Description
The `pyproject.toml` defines a CLI entry point `silence = "silence.cli:main"` at line 107, but the `silence/cli.py` module doesn't exist.

### Impact
- Installation completes but CLI command doesn't work
- Misleading to users expecting a CLI interface

### Recommendation
Create `silence/cli.py` with basic structure:
```python
"""Command-line interface for Silence."""
import argparse
from silence import Router, SilenceEngine

def main() -> None:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(description="Silence - Multi-level AI inference system")
    parser.add_argument("query", help="Query to process")
    parser.add_argument("--level", choices=["L0", "L1", "L2"], help="Force specific generation level")
    parser.add_argument("--context", help="Context as JSON string")
    
    args = parser.parse_args()
    
    router = Router()
    result = router.generate(args.query)
    print(f"Response: {result.output}")
    print(f"Level: {result.level}")
    print(f"Confidence: {result.confidence}")

if __name__ == "__main__":
    main()
```

---

## Issue 8: Code Quality - Update Deprecated Ruff Configuration

**Labels:** `enhancement`, `code-quality`, `low-priority`

### Description
The `pyproject.toml` uses deprecated ruff configuration format. Ruff warns that top-level linter settings should be moved to the `lint` section.

### Current (Deprecated)
```toml
[tool.ruff]
select = [...]
ignore = [...]
isort = {...}
per-file-ignores = {...}
```

### Recommended (New Format)
```toml
[tool.ruff]
target-version = "py311"
line-length = 100

[tool.ruff.lint]
select = [...]
ignore = [...]

[tool.ruff.lint.isort]
known-first-party = ["silence"]

[tool.ruff.lint.per-file-ignores]
"tests/**/*.py" = ["S101", "ANN"]
"__init__.py" = ["F401"]
```

### Reference
Ruff migration guide: https://docs.astral.sh/ruff/configuration/

---

## Issue 9: Code Quality - Implement TODO Items in Core Components

**Labels:** `enhancement`, `feature`, `medium-priority`

### Description
There are 4 TODO comments in core components indicating incomplete implementations:

1. **silence/api/server.py**: "TODO: Integrate with actual Router"
2. **silence/core/silence_engine.py**: "TODO: Implement actual risk calculation"
3. **silence/core/router.py**: "TODO: Implement actual confidence scoring logic using embeddings"
4. **silence/learning/loop.py**: "TODO: Implement persistence (JSON/SQLite/Redis)"

### Impact
- Incomplete core functionality
- Reduced system effectiveness
- Technical debt

### Recommendation
Prioritize and implement these TODOs:
1. **Priority 1:** Router integration in API server (needed for production)
2. **Priority 2:** Confidence scoring (core functionality)
3. **Priority 3:** Risk calculation in silence engine
4. **Priority 4:** Learning loop persistence

Each TODO should be a separate sub-task/issue.

---

## Issue 10: Code Quality - Fix Import Sorting Issues

**Labels:** `enhancement`, `code-quality`, `good-first-issue`

### Description
Ruff reports import sorting issues (I001) in multiple files. The most notable is in `silence/api/__init__.py`.

### Current
```python
from .server import create_app, QueryRequest, QueryResponse
from .websocket import WebSocketManager
```

### Should be (alphabetically sorted)
```python
from .server import QueryRequest, QueryResponse, create_app
from .websocket import WebSocketManager
```

### Recommendation
Run `ruff check --fix .` to automatically fix all import sorting issues, or configure your IDE to auto-sort imports on save.

### Files Affected
- `silence/api/__init__.py`
- Other files with import blocks (check with `ruff check .`)

---

## Summary Statistics

### By Priority
- **High Priority:** 2 issues (Security issues 1, 2)
- **Medium Priority:** 5 issues (Security issues 3, 4; Documentation 5; Build 6; Feature 7, 9)
- **Low Priority:** 3 issues (Code quality 8, 10)

### By Type
- **Security:** 4 issues (1, 2, 3, 4)
- **Documentation:** 1 issue (5)
- **Build/Infrastructure:** 1 issue (6)
- **Features:** 2 issues (7, 9)
- **Code Quality:** 2 issues (8, 10)

### Labels Distribution
- `security`: 4
- `enhancement`: 7
- `bug`: 2
- `documentation`: 1
- `good-first-issue`: 2
- `high-priority`: 2
- `medium-priority`: 5
- `low-priority`: 1

---

## How to Create These Issues

1. Go to https://github.com/fabriziosalmi/silence/issues/new
2. For each issue above:
   - Copy the title (e.g., "Security - Fix Jinja2 XSS Vulnerability in L1 Template Generator")
   - Copy the description content
   - Add the suggested labels
   - Submit the issue

Alternatively, you can use the GitHub CLI:
```bash
gh issue create --title "Security - Fix Jinja2 XSS Vulnerability in L1 Template Generator" \
  --body "$(cat issue1.md)" \
  --label "security,bug,high-priority"
```
