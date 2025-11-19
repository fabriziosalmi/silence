---
title: "Code Quality: Implement TODO Items in Core Components"
labels: ["enhancement", "feature", "medium-priority", "technical-debt"]
---

## Description
There are 4 TODO comments in core components indicating incomplete implementations that affect core functionality.

## TODO Items

### 1. API Server Router Integration (Priority: HIGH)
**File:** `silence/api/server.py`
**TODO:** "TODO: Integrate with actual Router"

**Current:**
```python
@app.post("/api/v1/query", response_model=QueryResponse)
async def query(request: QueryRequest) -> QueryResponse:
    # TODO: Integrate with actual Router
    return QueryResponse(
        response="This is a mock response",
        # ...
    )
```

**Impact:** API doesn't actually use the routing system - returns mock data

### 2. Confidence Scoring Logic (Priority: HIGH)
**File:** `silence/core/router.py`
**TODO:** "TODO: Implement actual confidence scoring logic using embeddings"

**Current:**
```python
def score(self, query: str, context: dict[str, Any]) -> float:
    # TODO: Implement actual confidence scoring logic using embeddings
    return 0.7
```

**Impact:** Router cannot make informed decisions about which level to use

### 3. Risk Calculation (Priority: MEDIUM)
**File:** `silence/core/silence_engine.py`
**TODO:** "TODO: Implement actual risk calculation"

**Current:**
```python
def _calculate_risk(self, query: str, context: dict[str, Any]) -> float:
    # TODO: Implement actual risk calculation
    return 0.1
```

**Impact:** Cannot properly detect dangerous queries (deletion, system commands, etc.)

### 4. Learning Loop Persistence (Priority: MEDIUM)
**File:** `silence/learning/loop.py`
**TODO:** "TODO: Implement persistence (JSON/SQLite/Redis)"

**Current:**
```python
def save_metrics(self) -> None:
    """Save metrics to persistent storage."""
    # TODO: Implement persistence (JSON/SQLite/Redis)
    pass
```

**Impact:** Metrics and learning data lost between restarts

## Recommended Approach

### Create Sub-Issues
Create separate issues for each TODO:
- #X1: Implement Router Integration in API Server
- #X2: Implement Embedding-based Confidence Scoring
- #X3: Implement Risk Calculation for Silence Engine
- #X4: Implement Learning Loop Persistence

### Implementation Order
1. **Confidence Scoring** (foundational for router decisions)
2. **API Router Integration** (enables production use)
3. **Risk Calculation** (safety feature)
4. **Learning Loop Persistence** (optimization feature)

## Acceptance Criteria

### TODO #1: API Router Integration
- [ ] Remove mock response
- [ ] Integrate actual Router
- [ ] Add error handling
- [ ] Add tests
- [ ] Remove TODO comment

### TODO #2: Confidence Scoring
- [ ] Implement embedding similarity calculation
- [ ] Use cached embeddings for performance
- [ ] Add confidence threshold tuning
- [ ] Add tests with known queries
- [ ] Remove TODO comment

### TODO #3: Risk Calculation
- [ ] Implement risk scoring algorithm
- [ ] Add dangerous pattern detection
- [ ] Add configurable risk thresholds
- [ ] Add tests with risky queries
- [ ] Remove TODO comment

### TODO #4: Learning Loop Persistence
- [ ] Choose storage backend (Redis recommended)
- [ ] Implement save/load methods
- [ ] Add migration support
- [ ] Add tests
- [ ] Remove TODO comment
