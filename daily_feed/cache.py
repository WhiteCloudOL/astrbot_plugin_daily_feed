"""Short-lived, byte-bounded storage for feed data and previews."""

import asyncio
from collections import OrderedDict


class ByteCache:
    """Expire idle entries even when nobody requests the same key again."""

    def __init__(self, capacity: int, max_bytes: int):
        self.capacity = capacity
        self.max_bytes = max_bytes
        self._size = 0
        self._items: OrderedDict[str, tuple[asyncio.TimerHandle, bytes, float]] = (
            OrderedDict()
        )

    def discard(self, key: str) -> None:
        """Release one value and cancel its expiry timer.

        Args:
            key: Entry to remove.
        """
        entry = self._items.pop(key, None)
        if entry:
            timer, data, _ = entry
            timer.cancel()
            self._size -= len(data)

    def get(self, key: str) -> tuple[bytes, float] | None:
        """Read a cached value and its remaining lifetime.

        Args:
            key: Cache identity.

        Returns:
            Payload and remaining seconds, or None for a miss.
        """
        entry = self._items.get(key)
        if not entry:
            return None
        timer, data, ttl = entry
        remaining = timer.when() - asyncio.get_running_loop().time()
        if remaining <= 0:
            self.discard(key)
            return None
        self._items.move_to_end(key)
        # Rounding a fractional TTL onto the monotonic clock can add a few ULPs.
        return data, min(ttl, remaining)

    def put(self, key: str, data: bytes, ttl: float) -> None:
        """Replace an entry, evicting least recently used values as needed.

        Args:
            key: Cache identity.
            data: Immutable payload.
            ttl: Lifetime in seconds.
        """
        self.discard(key)
        if len(data) > self.max_bytes or ttl <= 0:
            return
        while self._items and (
            len(self._items) >= self.capacity or self._size + len(data) > self.max_bytes
        ):
            self.discard(next(iter(self._items)))
        timer = asyncio.get_running_loop().call_later(ttl, self.discard, key)
        self._items[key] = (timer, data, ttl)
        self._size += len(data)

    def clear(self) -> None:
        """Release all payloads when the plugin stops."""
        for key in list(self._items):
            self.discard(key)
