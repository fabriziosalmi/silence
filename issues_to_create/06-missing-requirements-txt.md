---
title: "Build: Fix Dockerfile to Use pyproject.toml Instead of Missing requirements.txt"
labels: ["bug", "build", "medium-priority"]
---

## Description
The Dockerfile references `requirements.txt` and `requirements-dev.txt` at lines 14-15, but these files don't exist. The project uses `pyproject.toml` for dependency management.

**File:** `Dockerfile:14-15`

## Impact
- Docker build will fail at line 14: `COPY requirements.txt requirements-dev.txt ./`
- Cannot deploy using Docker
- Inconsistency between documented setup and actual implementation

## Current Dockerfile
```dockerfile
# Copy requirements
COPY requirements.txt requirements-dev.txt ./

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt
```

## Recommended Fix

### Option 1: Update Dockerfile to use pyproject.toml (Recommended)
```dockerfile
# Copy project configuration
COPY pyproject.toml README.md ./

# Copy source code (needed for editable install)
COPY silence/ ./silence/

# Install Python dependencies
RUN pip install --no-cache-dir -e .
```

### Option 2: Generate requirements.txt files
```bash
# Install pip-tools
pip install pip-tools

# Generate requirements files
pip-compile pyproject.toml -o requirements.txt
pip-compile --extra dev pyproject.toml -o requirements-dev.txt
```

Then add to `.gitignore`:
```
requirements.txt
requirements-dev.txt
```

And add to CI/CD to regenerate:
```yaml
- name: Generate requirements
  run: |
    pip install pip-tools
    pip-compile pyproject.toml -o requirements.txt
```

## Recommended Approach
**Option 1** is recommended because:
- Single source of truth (pyproject.toml)
- No need to maintain multiple dependency files
- Follows modern Python packaging standards
- Simpler CI/CD

## Additional Cleanup
Also update the instructions in README.md if they reference requirements.txt
