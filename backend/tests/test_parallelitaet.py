"""Obergrenze gleichzeitiger Anfragen (app/core/concurrency.py, NFR-001).

Der Lasttest zu 1.0.0 fand einen Deadlock zwischen dem Thread-Pool von FastAPI und dem
Verbindungspool der Datenbank. Die Middleware lässt nur so viele Anfragen gleichzeitig in die
Anwendung, wie der Pool Verbindungen hat; weitere warten, ohne Thread und Verbindung zu belegen.
"""

import asyncio

import pytest

from app.core.concurrency import BUSY_MESSAGE, ConcurrencyLimitMiddleware
from app.core.config import Settings, get_settings
from app.db.session import get_engine


class _Slow:
    """ASGI-Anwendung, die zählt, wie viele Anfragen gleichzeitig in ihr sind."""

    def __init__(self, delay: float) -> None:
        self.delay = delay
        self.inside = 0
        self.peak = 0

    async def __call__(self, scope, receive, send) -> None:
        self.inside += 1
        self.peak = max(self.peak, self.inside)
        try:
            await asyncio.sleep(self.delay)
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})
        finally:
            self.inside -= 1


async def _call(app) -> tuple[int, bytes]:
    messages: list[dict] = []

    async def receive():
        return {"type": "http.request", "body": b""}

    async def send(message):
        messages.append(message)

    await app({"type": "http", "method": "GET", "path": "/api/x", "headers": []}, receive, send)
    status = next(m["status"] for m in messages if m["type"] == "http.response.start")
    body = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
    return status, body


def test_begrenzt_und_laesst_der_reihe_nach_durch():
    inner = _Slow(0.05)
    app = ConcurrencyLimitMiddleware(inner, limit=3, timeout=5)

    async def run():
        return await asyncio.gather(*(_call(app) for _ in range(12)))

    results = asyncio.run(run())
    assert [status for status, _ in results] == [200] * 12  # alle bearbeitet, keine abgewiesen
    assert inner.peak == 3  # nie mehr als die Grenze gleichzeitig


def test_zu_lange_wartezeit_ergibt_503():
    inner = _Slow(0.5)
    app = ConcurrencyLimitMiddleware(inner, limit=1, timeout=0.05)

    async def run():
        return await asyncio.gather(_call(app), _call(app))

    results = sorted(asyncio.run(run()))
    assert results[0][0] == 200
    assert results[1][0] == 503 and BUSY_MESSAGE.encode() in results[1][1]
    assert inner.peak == 1


def test_wartende_belegen_keinen_platz():
    """Nach einer Abweisung ist der Platz wieder frei (kein Leck im Semaphor)."""
    inner = _Slow(0.2)
    app = ConcurrencyLimitMiddleware(inner, limit=1, timeout=0.01)

    async def run():
        first = await asyncio.gather(_call(app), _call(app), _call(app))
        return sorted(status for status, _ in first), await _call(app)

    first, after = asyncio.run(run())
    assert first == [200, 503, 503]
    assert after[0] == 200


def test_grenze_mindestens_eins():
    with pytest.raises(ValueError):
        ConcurrencyLimitMiddleware(_Slow(0), limit=0, timeout=1)


def test_poolgroesse_aus_einstellungen():
    assert get_settings().db_pool_size == 10
    with pytest.raises(ValueError):
        Settings(db_pool_size=40)  # nicht mehr als die Threads von FastAPI
    with pytest.raises(ValueError):
        Settings(db_pool_size=1)
    engine = get_engine()
    if engine.dialect.name == "postgresql":
        assert engine.pool.size() == 10


def test_anwendung_nutzt_die_grenze(client):
    """Die Middleware ist in der Anwendung aktiv; normale Anfragen gehen durch."""
    stack = client.app.user_middleware
    assert any(m.cls is ConcurrencyLimitMiddleware for m in stack)
    assert client.get("/api/health").status_code == 200
