---
title: "Security: Replace MD5 Hash with Secure Alternative in Distributed Cache"
labels: ["security", "enhancement", "high-priority"]
---

## Description
The distributed cache uses MD5 for consistent hashing. While MD5 is acceptable for non-cryptographic purposes like consistent hashing, Bandit flags it as a security concern and modern alternatives are available.

**File:** `silence/cache/distributed_cache.py:144`

## Security Impact
- **Severity:** HIGH (flagged by Bandit)
- **CWE-327:** Use of Broken or Risky Cryptographic Algorithm
- Bandit Issue: B324

## Current Code
```python
hash_value = int(hashlib.md5(key.encode()).hexdigest(), 16)
```

## Recommended Fix

### Option 1 - Mark as non-security usage (Python 3.9+)
```python
hash_value = int(hashlib.md5(key.encode(), usedforsecurity=False).hexdigest(), 16)
```

### Option 2 - Use xxhash (faster, modern alternative)
```python
import xxhash
hash_value = xxhash.xxh64(key.encode()).intdigest()
```

### Option 3 - Use hashlib.sha256
```python
hash_value = int(hashlib.sha256(key.encode()).hexdigest(), 16)
```

## Reference
- https://bandit.readthedocs.io/en/1.9.1/plugins/b324_hashlib.html
- https://docs.python.org/3/library/hashlib.html
