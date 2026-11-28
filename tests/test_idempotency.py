import os
import time
import tempfile
import pytest
from idempotency.models import IdempotencyRecord
from idempotency.store import MemoryStore, FileStore
from idempotency.middleware import IdempotencyMiddleware, IdempotencyConflict
from idempotency.retry import exponential_backoff, SafeRetry


def test_first_call_executes_handler():
    store = MemoryStore()
    mw = IdempotencyMiddleware(store)
    executed = False

    def handler():
        nonlocal executed
        executed = True
        return 200, "success"

    status, body = mw.process("key1", handler)
    assert executed is True
    assert status == 200
    assert body == "success"


def test_duplicate_key_returns_cached_response():
    store = MemoryStore()
    mw = IdempotencyMiddleware(store)
    call_count = 0

    def handler():
        nonlocal call_count
        call_count += 1
        return 201, f"item_{call_count}"

    s1, b1 = mw.process("idem_dup", handler)
    s2, b2 = mw.process("idem_dup", handler)
    assert call_count == 1
    assert s1 == s2 == 201
    assert b1 == b2 == "item_1"


def test_pending_key_raises_conflict():
    store = MemoryStore()
    mw = IdempotencyMiddleware(store)
    store.set(IdempotencyRecord("key_pend", "pending", "", 0, time.time(), time.time() + 100))

    def handler():
        return 200, "ok"

    with pytest.raises(IdempotencyConflict):
        mw.process("key_pend", handler)


def test_expired_record_not_returned():
    store = MemoryStore()
    mw = IdempotencyMiddleware(store, ttl=1)
    record = IdempotencyRecord("key_exp", "complete", "old_val", 200, time.time() - 10, time.time() - 1)
    store.set(record)
    assert store.get("key_exp") is None


def test_file_store_persists_and_retrieves():
    with tempfile.TemporaryDirectory() as tmpdir:
        store = FileStore(tmpdir)
        now = time.time()
        rec = IdempotencyRecord("disk_key", "complete", "disk_val", 200, now, now + 3600)
        store.set(rec)
        retrieved = store.get("disk_key")
        assert retrieved is not None
        assert retrieved.response_body == "disk_val"
        assert retrieved.response_status == 200


def test_exponential_backoff_values():
    assert exponential_backoff(0, base=0.5) == 0.5
    assert exponential_backoff(1, base=0.5) == 1.0
    assert exponential_backoff(2, base=0.5) == 2.0
    assert exponential_backoff(10, base=0.5, max_wait=10.0) == 10.0
