from dataclasses import dataclass
from typing import Optional


@dataclass
class IdempotencyRecord:
    key: str
    status: str
    response_body: str
    response_status: int
    created_at: float
    expires_at: float
