import logging
import threading

log = logging.getLogger(__name__)


class MemoryCounter:
    backend = "memory"

    def __init__(self):
        self._data: dict[str, int] = {}
        self._lock = threading.Lock()

    def incr(self, key: str) -> int:
        with self._lock:
            self._data[key] = self._data.get(key, 0) + 1
            return self._data[key]

    def get(self, key: str) -> int:
        with self._lock:
            return self._data.get(key, 0)

    def ping(self) -> bool:
        return True


class RedisCounter:
    backend = "redis"

    def __init__(self, client):
        self._r = client

    def incr(self, key: str) -> int:
        return int(self._r.incr(key))

    def get(self, key: str) -> int:
        return int(self._r.get(key) or 0)

    def ping(self) -> bool:
        try:
            return bool(self._r.ping())
        except Exception:
            return False


def make_counter(host: str | None, port: int):
    if not host:
        log.info("REDIS_HOST не задан — используется счётчик в памяти")
        return MemoryCounter()

    import redis

    log.info("Счётчик хранится в Redis %s:%s", host, port)
    client = redis.Redis(
        host=host,
        port=port,
        socket_connect_timeout=2,
        socket_timeout=2,
        decode_responses=True,
    )
    return RedisCounter(client)
