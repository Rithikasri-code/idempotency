import time
import random
from typing import Callable, Any


def exponential_backoff(attempt: int, base: float = 0.5, max_wait: float = 30.0) -> float:
    wait = base * (2 ** attempt)
    return min(wait, max_wait)


class SafeRetry:
    def __init__(self, max_attempts: int = 3, backoff_base: float = 0.5, max_wait: float = 30.0):
        self.max_attempts = max_attempts
        self.backoff_base = backoff_base
        self.max_wait = max_wait

    def execute(self, fn: Callable, idempotency_key: str, *args, **kwargs) -> Any:
        last_error = None
        for attempt in range(self.max_attempts):
            try:
                return fn(*args, idempotency_key=idempotency_key, **kwargs)
            except Exception as e:
                last_error = e
                if attempt < self.max_attempts - 1:
                    wait = exponential_backoff(attempt, self.backoff_base, self.max_wait)
                    time.sleep(wait)
        raise last_error
