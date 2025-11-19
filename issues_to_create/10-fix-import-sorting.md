---
title: "Code Quality: Fix Import Sorting Issues"
labels: ["enhancement", "code-quality", "good-first-issue"]
---

## Description
Ruff reports import sorting issues (I001) in multiple files. These can be automatically fixed but should be addressed for code consistency.

## Affected Files
- `silence/api/__init__.py`
- Other files with unsorted import blocks

## Example Issue in `silence/api/__init__.py`

### Current (Unsorted)
```python
from .server import create_app, QueryRequest, QueryResponse
from .websocket import WebSocketManager
```

### Expected (Alphabetically Sorted)
```python
from .server import QueryRequest, QueryResponse, create_app
from .websocket import WebSocketManager
```

## How to Fix

### Option 1: Automatic Fix (Recommended)
Run ruff with auto-fix enabled:
```bash
ruff check --fix .
```

### Option 2: Manual Fix
Update imports in each file to follow alphabetical order:
- Within each import statement
- Between import statements

### Option 3: Configure IDE
Configure your IDE to auto-sort imports on save:

**VS Code** (`.vscode/settings.json`):
```json
{
  "editor.codeActionsOnSave": {
    "source.organizeImports": true
  },
  "[python]": {
    "editor.defaultFormatter": "charliermarsh.ruff"
  }
}
```

**PyCharm**:
- Settings → Editor → Code Style → Python → Imports
- Enable "Optimize imports on the fly"

## Validation
After fixing, verify with:
```bash
ruff check .
```

Should not show any I001 warnings.

## Additional Benefits
- Reduces merge conflicts in import statements
- Makes it easier to spot duplicate imports
- Improves code readability
- Enforces consistent style across the codebase

## Related Configuration
The project already has isort configuration in `pyproject.toml`:
```toml
[tool.ruff.isort]
known-first-party = ["silence"]
```

After updating to the new ruff config format (see Issue #8), this should be:
```toml
[tool.ruff.lint.isort]
known-first-party = ["silence"]
```
