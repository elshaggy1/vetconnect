"""Chequeo de salud: lo usan docker-compose, Render y UptimeRobot (este último con HEAD)."""
import pytest

pytestmark = pytest.mark.integration


async def test_health_get_checks_database(client):
    r = await client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


async def test_health_accepts_head_for_uptime_monitors(client):
    r = await client.head("/health")
    assert r.status_code == 200
    assert r.content == b""
