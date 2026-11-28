import time
import functools
from typing import Callable, Tuple
from idempotency.models import IdempotencyRecord
from idempotency.store import IdempotencyStore


class IdempotencyConflict(Exception):
    pass


class IdempotencyMiddleware:
    def __init__(self, store: IdempotencyStore, header_name: str = "Idempotency-Key", ttl: int = 86400):
        self.store = store
        self.header_name = header_name
        self.ttl = ttl

    def process(self, key: str, handler: Callable, *args, **kwargs) -> Tuple[int, str]:
        if not key:
            return handler(*args, **kwargs)

        existing = self.store.get(key)
        if existing:
            if existing.status == "complete":
                return existing.response_status, existing.response_body
            if existing.status == "pending":
                raise IdempotencyConflict(f"Request with idempotency key '{key}' is already in progress")

        now = time.time()
        pending_record = IdempotencyRecord(
            key=key,
            status="pending",
            response_body="",
            response_status=0,
            created_at=now,
            expires_at=now + self.ttl if self.ttl > 0 else 0,
        )
        self.store.set(pending_record)

        try:
            status_code, body = handler(*args, **kwargs)
            completed_record = IdempotencyRecord(
                key=key,
                status="complete",
                response_body=body,
                response_status=status_code,
                created_at=now,
                expires_at=now + self.ttl if self.ttl > 0 else 0,
            )
            self.store.set(completed_record)
            return status_code, body
        except Exception as exc:
            failed_record = IdempotencyRecord(
                key=key,
                status="failed",
                response_body=str(exc),
                response_status=500,
                created_at=now,
                expires_at=now + self.ttl if self.ttl > 0 else 0,
            )
            self.store.set(failed_record)
            raise exc

    def wrap(self, handler: Callable) -> Callable:
        @functools.wraps(handler)
        def wrapper(*args, **kwargs):
            key = kwargs.pop("idempotency_key", None)
            return self.process(key, handler, *args, **kwargs)
        return wrapper
