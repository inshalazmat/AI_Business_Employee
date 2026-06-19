"""
Retry Handler for AI Employee Gold Tier
Implements exponential backoff retry logic for transient errors.
"""

import time
import logging
from functools import wraps
from typing import Callable, Type, Tuple

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("retry-handler")

class TransientError(Exception):
    """Base class for transient errors that should be retried."""
    pass

def with_retry(max_attempts: int = 3, base_delay: float = 1.0,
               max_delay: float = 60.0,
               exceptions: Tuple[Type[Exception], ...] = (TransientError,)):
    """
    Decorator that implements exponential backoff retry logic.

    Args:
        max_attempts: Maximum number of attempts before giving up
        base_delay: Base delay in seconds for exponential backoff
        max_delay: Maximum delay in seconds between attempts
        exceptions: Tuple of exception types to catch and retry on

    Returns:
        Decorated function with retry logic
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None

            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt == max_attempts - 1:
                        # Last attempt failed, re-raise the exception
                        logger.error(f"All {max_attempts} attempts failed for {func.__name__}. Last error: {e}")
                        raise

                    # Calculate delay with exponential backoff
                    delay = min(base_delay * (2 ** attempt), max_delay)
                    logger.warning(f"Attempt {attempt + 1} failed for {func.__name__}, retrying in {delay}s. Error: {e}")
                    time.sleep(delay)
                except Exception as e:
                    # Non-transient error, don't retry
                    logger.error(f"Non-transient error in {func.__name__}: {e}")
                    raise

            # This should never be reached, but just in case
            if last_exception:
                raise last_exception

        return wrapper
    return decorator

# Convenience decorators for common use cases
def retry_transient(max_attempts: int = 3):
    """Retry on transient errors with default settings."""
    return with_retry(max_attempts=max_attempts)

def retry_network(max_attempts: int = 3, base_delay: float = 1.0, max_delay: float = 30.0):
    """Retry on network-related errors."""
    return with_retry(
        max_attempts=max_attempts,
        base_delay=base_delay,
        max_delay=max_delay,
        exceptions=(TransientError, ConnectionError, TimeoutError)
    )

def retry_api(max_attempts: int = 3, base_delay: float = 2.0, max_delay: float = 60.0):
    """Retry on API-related errors."""
    return with_retry(
        max_attempts=max_attempts,
        base_delay=base_delay,
        max_delay=max_delay,
        exceptions=(TransientError,)
    )

# Example usage:
if __name__ == "__main__":
    # Example of how to use the retry decorator
    @retry_transient(max_attempts=3)
    def unreliable_function():
        import random
        if random.random() < 0.7:  # 70% chance of failure
            raise TransientError("Random transient error")
        return "Success!"

    try:
        result = unreliable_function()
        print(f"Result: {result}")
    except TransientError as e:
        print(f"Failed after retries: {e}")