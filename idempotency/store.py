import json
import os
import time
import threading
from abc import ABC, abstractmethod
from typing import Optional
from idempotency.models import IdempotencyRecord


class IdempotencyStore(ABC):
    @abstractmethod
    def get(self, key: str) -> Optional[IdempotencyRecord]:
        pass

    @abstractmethod
    def set(self, record: IdempotencyRecord) -> None:
        pass

    @abstractmethod
    def delete(self, key: str) -> bool:
        pass

    @abstractmethod
    def cleanup_expired(self) -> int:
        pass


class MemoryStore(IdempotencyStore):
    def __init__(self):
        self._lock = threading.Lock()
        self._records = {}

    def get(self, key: str) -> Optional[IdempotencyRecord]:
        with self._lock:
            rec = self._records.get(key)
            if not rec:
                return None
            if rec.expires_at > 0 and time.time() > rec.expires_at:
                del self._records[key]
                return None
            return rec

    def set(self, record: IdempotencyRecord) -> None:
        with self._lock:
            self._records[record.key] = record

    def delete(self, key: str) -> bool:
        with self._lock:
            if key in self._records:
                del self._records[key]
                return True
            return False

    def cleanup_expired(self) -> int:
        now = time.time()
        with self._lock:
            to_remove = [k for k, v in self._records.items() if v.expires_at > 0 and now > v.expires_at]
            for k in to_remove:
                del self._records[k]
            return len(to_remove)


class FileStore(IdempotencyStore):
    def __init__(self, directory: str):
        self.directory = directory
        os.makedirs(directory, exist_ok=True)
        self._lock = threading.Lock()

    def _file_path(self, key: str) -> str:
        safe_key = "".join(c for c in key if c.isalnum() or c in ("-", "_"))
        return os.path.join(self.directory, f"{safe_key}.json")

    def get(self, key: str) -> Optional[IdempotencyRecord]:
        with self._lock:
            path = self._file_path(key)
            if not os.path.exists(path):
                return None
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                rec = IdempotencyRecord(**data)
                if rec.expires_at > 0 and time.time() > rec.expires_at:
                    os.remove(path)
                    return None
                return rec
            except Exception:
                return None

    def set(self, record: IdempotencyRecord) -> None:
        with self._lock:
            path = self._file_path(record.key)
            tmp_path = path + ".tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(record.__dict__, f)
            os.replace(tmp_path, path)

    def delete(self, key: str) -> bool:
        with self._lock:
            path = self._file_path(key)
            if os.path.exists(path):
                os.remove(path)
                return True
            return False

    def cleanup_expired(self) -> int:
        now = time.time()
        removed = 0
        with self._lock:
            for fname in os.listdir(self.directory):
                if not fname.endswith(".json"):
                    continue
                path = os.path.join(self.directory, fname)
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if data.get("expires_at", 0) > 0 and now > data["expires_at"]:
                        os.remove(path)
                        removed += 1
                except Exception:
                    pass
        return removed
