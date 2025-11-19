---
title: "Security: Make API Server Host Binding Configurable"
labels: ["security", "enhancement", "medium-priority"]
---

## Description
The API server binds to `0.0.0.0` which exposes it to all network interfaces. This is a security concern in production environments and should be configurable.

**File:** `silence/api/server.py:226`

## Security Impact
- **Severity:** MEDIUM
- **CWE-605:** Multiple Binds to the Same Port
- Unnecessary network exposure
- Bandit Issue: B104

## Current Code
```python
if __name__ == "__main__":
    app = create_app()
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

## Recommended Fix
```python
import os

if __name__ == "__main__":
    app = create_app()
    host = os.getenv("API_HOST", "127.0.0.1")  # Default to localhost
    port = int(os.getenv("API_PORT", "8000"))
    uvicorn.run(app, host=host, port=port)
```

## Additional Changes
Update `docker-compose.yml` to explicitly set:
```yaml
environment:
  - API_HOST=0.0.0.0  # Explicit in Docker
  - API_PORT=8000
```

## Reference
- https://bandit.readthedocs.io/en/1.9.1/plugins/b104_hardcoded_bind_all_interfaces.html
