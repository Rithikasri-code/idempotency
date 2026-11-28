# idempotency

Idempotency key middleware, duplicate request deduplication, and safe retry execution library for Python services.

## Overview

idempotency provides robust request deduplication and concurrent retry protection for payment handlers and financial endpoints. When clients resend requests due to transient network drops, the middleware intercepts repeated keys and safely serves stored responses without re-executing stateful side effects.

## Features

- Pluggable storage adapters: in-memory thread-safe `MemoryStore` and persistent atomic `FileStore`
- State-machine lifecycle: `pending`, `complete`, and `failed` tracking
- In-flight request collision guard raising `IdempotencyConflict` on duplicate concurrent submissions
- Exponential backoff retry helper (`SafeRetry`) guaranteed safe across network faults
- Configurable TTL with automated expiry cleanup

## Installation

```bash
pip install -r requirements.txt
pip install -e .
```

## Usage

### Direct Process Interface

```python
from idempotency.store import MemoryStore
from idempotency.middleware import IdempotencyMiddleware

store = MemoryStore()
middleware = IdempotencyMiddleware(store=store, ttl=86400)

def handle_payment(amount: int):
    return 200, f'{{"status": "charged", "amount": {amount}}}'

status, body = middleware.process("idem_tx_001", handle_payment, 5000)
```

### Decorator Pattern

```python
@middleware.wrap
def handle_refund(charge_id: str):
    return 200, '{"refunded": true}'

status, body = handle_refund("ch_123", idempotency_key="idem_ref_999")
```

### Safe Retry Execution

```python
from idempotency.retry import SafeRetry

client = SafeRetry(max_attempts=3, backoff_base=0.5)
result = client.execute(handle_payment, "idem_retry_key", amount=2500)
```

## CLI Reference

Inspect stored records:

```bash
python -m idempotency.cli inspect --store-dir /var/data/idempotency
```

Clean up expired entries:

```bash
python -m idempotency.cli cleanup --store-dir /var/data/idempotency
```

Run demo:

```bash
python -m idempotency.cli demo
```

## Architecture

- `idempotency.models`: IdempotencyRecord dataclass
- `idempotency.store`: Abstract store, MemoryStore, and FileStore
- `idempotency.middleware`: IdempotencyMiddleware handler interceptor
- `idempotency.retry`: Exponential backoff and safe retry loop
- `idempotency.cli`: Inspect, cleanup, and demo commands

## Testing

```bash
python -m pytest tests/
```

## License

MIT
