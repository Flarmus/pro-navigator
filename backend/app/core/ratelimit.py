"""Простое ограничение частоты запросов в памяти процесса (защита входа от перебора паролей).

Для одного экземпляра API этого достаточно; при горизонтальном масштабировании
счётчики стоит вынести в Redis.
"""

import time
from collections import deque
from threading import Lock


class RateLimiter:
    """Не больше `limit` событий на ключ за скользящее окно `window` секунд."""

    def __init__(self, limit: int, window: float) -> None:
        self.limit = limit
        self.window = window
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()

    def hit(self, key: str) -> bool:
        """Учесть попытку. False — лимит исчерпан, запрос нужно отклонить."""
        now = time.monotonic()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] > self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            if len(self._hits) > 10_000:  # не даём словарю расти бесконечно
                self._hits = {
                    k: v for k, v in self._hits.items() if v and now - v[-1] <= self.window
                }
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
