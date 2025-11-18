"""Pytest configuration and fixtures."""

import pytest


@pytest.fixture
def sample_query() -> str:
    """Sample query for testing."""
    return "How do I convert a list to a set in Python?"


@pytest.fixture
def sample_context() -> dict:
    """Sample context for testing."""
    return {
        "user_id": "test_user",
        "session_id": "test_session",
        "language": "python",
    }


@pytest.fixture
def mock_embeddings():
    """Mock embeddings for testing."""
    import numpy as np

    return np.random.rand(384).astype(np.float32)
