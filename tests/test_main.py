import fakeredis
import pytest
from fastapi.testclient import TestClient

from app.main import app, get_redis


@pytest.fixture
def fake_redis():
    server = fakeredis.FakeServer()
    client = fakeredis.FakeRedis(server=server, decode_responses=True)
    app.dependency_overrides[get_redis] = lambda: client
    yield server
    app.dependency_overrides.clear()


@pytest.fixture
def client(fake_redis):
    return TestClient(app)


def test_root_counts_visits(client):
    assert client.get("/").json()["visits"] == 1
    assert client.get("/").json()["visits"] == 2


def test_liveness(client):
    resp = client.get("/health/live")
    assert resp.status_code == 200
    assert resp.json() == {"status": "alive"}


def test_readiness_ok(client):
    resp = client.get("/health/ready")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ready"


def test_readiness_fails_when_redis_down(client, fake_redis):
    fake_redis.connected = False
    resp = client.get("/health/ready")
    assert resp.status_code == 503
