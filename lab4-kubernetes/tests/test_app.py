import pytest

from app import create_app
from app.counter import RedisCounter


class FakeRedis:

    def __init__(self):
        self.data = {}

    def incr(self, key):
        self.data[key] = self.data.get(key, 0) + 1
        return self.data[key]

    def get(self, key):
        return self.data.get(key)

    def ping(self):
        return True


@pytest.fixture
def client():
    app = create_app({"TESTING": True, "REDIS_HOST": None})
    return app.test_client()


def test_greeting_default(client):
    resp = client.get("/greeting")
    assert resp.status_code == 200
    assert resp.get_json() == {"id": 1, "content": "Hello, World!"}


def test_greeting_id_increments_and_uses_name(client):
    client.get("/greeting")
    resp = client.get("/greeting?name=Docker")
    assert resp.get_json() == {"id": 2, "content": "Hello, Docker!"}


def test_index_page_escapes_name(client):
    resp = client.get("/?name=<b>Valeriy</b>")
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "Hello, &lt;b&gt;Valeriy&lt;/b&gt;!" in html
    assert "<b>Valeriy</b>" not in html


def test_visits_counted(client):
    client.get("/")
    client.get("/")
    assert client.get("/api/info").get_json()["visits"] == 2


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "UP", "storage": "memory", "storage_status": "UP"}


def test_served_by_header(client):
    assert client.get("/health").headers["X-Served-By"]


def test_redis_backend():
    app = create_app({"TESTING": True, "COUNTER": RedisCounter(FakeRedis())})
    c = app.test_client()
    c.get("/greeting")
    info = c.get("/api/info").get_json()
    assert info["storage"] == "redis"
    assert info["greetings"] == 1
