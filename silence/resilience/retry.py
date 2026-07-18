"""Retry logic with exponential backoff.

Provides decorator and function for retrying failed operations.
"""

import logging
import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


@dataclass
class RetryPolicy:
    """Retry policy configuration."""

    max_attempts: int = 3  # Max retry attempts
    base_delay: float = 1.0  # Initial delay in seconds
    max_delay: float = 60.0  # Max delay in seconds
    exponential_base: float = 2.0  # Exponential backoff base
    jitter: bool = True  # Add randomness to delay
    retryable_exceptions: tuple = (Exception,)  # Exceptions to retry


def retry_with_backoff(
    func: Callable[..., T],
    policy: RetryPolicy | None = None,
    *args,
    **kwargs,
) -> T:
    """Retry function with exponential backoff.

    Args:
        func: Function to retry
        policy: Retry policy
        *args: Positional arguments for func
        **kwargs: Keyword arguments for func

    Returns:
        Function result

    Raises:
        Exception: Last exception if all retries exhausted
    """
    policy = policy or RetryPolicy()
    last_exception = None

    for attempt in range(policy.max_attempts):
        try:
            return func(*args, **kwargs)

        except policy.retryable_exceptions as e:
            last_exception = e

            if attempt == policy.max_attempts - 1:
                logger.error(
                    f"All {policy.max_attempts} retry attempts exhausted for {func.__name__}"
                )
                raise

            # Calculate delay with exponential backoff
            delay = min(
                policy.base_delay * (policy.exponential_base**attempt),
                policy.max_delay,
            )

            # Add jitter to prevent thundering herd
            if policy.jitter:
                delay *= random.uniform(0.5, 1.5)

            logger.warning(
                f"Retry attempt {attempt + 1}/{policy.max_attempts} "
                f"for {func.__name__} after {delay:.2f}s (error: {e})"
            )

            time.sleep(delay)

    # Should never reach here, but just in case
    raise last_exception


def retry_decorator(policy: RetryPolicy | None = None):
    """Decorator for retrying functions.

    Args:
        policy: Retry policy

    Returns:
        Decorated function
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        def wrapper(*args, **kwargs) -> T:
            return retry_with_backoff(func, policy, *args, **kwargs)

        return wrapper

    return decorator
