---
title: "Code Quality: Update Deprecated Ruff Configuration Format"
labels: ["enhancement", "code-quality", "low-priority", "good-first-issue"]
---

## Description
The `pyproject.toml` uses deprecated ruff configuration format. Ruff warns that top-level linter settings should be moved to the `lint` section.

## Current Warning
```
warning: The top-level linter settings are deprecated in favour of their counterparts in the `lint` section. Please update the following options in `pyproject.toml`:
  - 'ignore' -> 'lint.ignore'
  - 'select' -> 'lint.select'
  - 'isort' -> 'lint.isort'
  - 'per-file-ignores' -> 'lint.per-file-ignores'
```

## Current Configuration (Deprecated)
```toml
[tool.ruff]
target-version = "py311"
line-length = 100
select = [
    "E",   # pycodestyle errors
    "W",   # pycodestyle warnings
    # ... more rules
]
ignore = [
    "ANN101", # Missing type annotation for self
    "ANN102", # Missing type annotation for cls
    "S101",   # Use of assert detected
]

[tool.ruff.per-file-ignores]
"tests/**/*.py" = ["S101", "ANN"]
"__init__.py" = ["F401"]

[tool.ruff.isort]
known-first-party = ["silence"]
```

## Recommended Configuration (New Format)
```toml
[tool.ruff]
target-version = "py311"
line-length = 100

[tool.ruff.lint]
select = [
    "E",   # pycodestyle errors
    "W",   # pycodestyle warnings
    "F",   # pyflakes
    "I",   # isort
    "C",   # flake8-comprehensions
    "B",   # flake8-bugbear
    "UP",  # pyupgrade
    "N",   # pep8-naming
    "ANN", # flake8-annotations
    "S",   # flake8-bandit
    "A",   # flake8-builtins
    "SIM", # flake8-simplify
    "TCH", # flake8-type-checking
]
ignore = [
    "S101",   # Use of assert detected (ok in tests)
]

[tool.ruff.lint.per-file-ignores]
"tests/**/*.py" = ["S101", "ANN"]
"__init__.py" = ["F401"]

[tool.ruff.lint.isort]
known-first-party = ["silence"]
```

## Additional Cleanup
Remove deprecated rules from ignore list:
```toml
# These rules have been removed and can be deleted:
# "ANN101", # Missing type annotation for self (removed in Ruff)
# "ANN102", # Missing type annotation for cls (removed in Ruff)
```

## Reference
- Ruff configuration docs: https://docs.astral.sh/ruff/configuration/
- Ruff migration guide: https://docs.astral.sh/ruff/migration/
