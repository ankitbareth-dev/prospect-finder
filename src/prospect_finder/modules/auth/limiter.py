from collections import OrderedDict, deque
from math import ceil
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request

WINDOW = 60
LIMIT = 10
MAX_CLIENTS = 10000
_attempts: OrderedDict[str, deque[float]] = OrderedDict()
_lock = Lock()


def limit_login(request: Request) -> None:
    """Count all login attempts per client IP within this worker."""
    client = request.client.host if request.client else "unknown"
    with _lock:
        now = monotonic()
        while _attempts:
            oldest = next(iter(_attempts.values()))
            if oldest[-1] > now - WINDOW:
                break
            _attempts.popitem(last=False)

        if client not in _attempts and len(_attempts) >= MAX_CLIENTS:
            raise HTTPException(
                429, "Too many login requests", headers={"Retry-After": "60"}
            )
        hits = _attempts.setdefault(client, deque())
        while hits and hits[0] <= now - WINDOW:
            hits.popleft()
        if len(hits) >= LIMIT:
            raise HTTPException(
                429,
                "Too many login attempts",
                headers={"Retry-After": str(ceil(hits[0] + WINDOW - now))},
            )
        hits.append(now)
        _attempts.move_to_end(client)
