"""Obergrenze für gleichzeitig bearbeitete Anfragen (NFR-001, gefunden im Lasttest zu 1.0.0).

Synchrone Endpunkte laufen in FastAPI in einem Thread-Pool (40 Threads). Abhängigkeiten (z. B. die
Anmeldeprüfung), der Endpunkt selbst und das Prüfen der Antwort sind jeweils eigene Schritte im
Pool. Zwischen zwei Schritten gibt eine Anfrage ihren Thread frei, hält aber ihre
Datenbankverbindung. Kommen mehr Anfragen gleichzeitig, als Threads und Verbindungen zusammen
reichen, belegen neue Anfragen alle Threads und warten auf eine Verbindung, während die Anfragen
mit Verbindung auf einen Thread warten: ein Deadlock, der erst nach der Wartezeit des Pools
(30 s) mit Fehler 500 endet und sich unter anhaltender Last immer wieder einstellt.

Diese Middleware lässt höchstens ``limit`` Anfragen gleichzeitig in die Anwendung – so viele, wie
der Pool feste Verbindungen hat (``LH_DB_POOL_SIZE``). Weitere warten in der Ereignisschleife, ohne
Thread und ohne Verbindung, und kommen der Reihe nach dran. Wer länger als ``timeout`` Sekunden
wartet, erhält 503 mit einer verständlichen Meldung.
"""

import asyncio
import json

from starlette.types import ASGIApp, Receive, Scope, Send

BUSY_MESSAGE = "Der Server ist gerade ausgelastet. Bitte in einem Moment erneut versuchen."


class ConcurrencyLimitMiddleware:
    def __init__(self, app: ASGIApp, limit: int, timeout: float) -> None:
        if limit < 1:
            raise ValueError("limit muss mindestens 1 sein")
        self.app = app
        self.limit = limit
        self.timeout = timeout
        self._loop: asyncio.AbstractEventLoop | None = None
        self._semaphore: asyncio.Semaphore | None = None

    def _current(self) -> asyncio.Semaphore:
        # Ein Semaphor gehört zu einer Ereignisschleife. Im Betrieb gibt es genau eine; der
        # Testclient startet je Anfrage eine neue.
        loop = asyncio.get_running_loop()
        if self._semaphore is None or self._loop is not loop:
            self._loop, self._semaphore = loop, asyncio.Semaphore(self.limit)
        return self._semaphore

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        semaphore = self._current()
        try:
            await asyncio.wait_for(semaphore.acquire(), self.timeout)
        except TimeoutError:
            await _busy(send)
            return
        try:
            await self.app(scope, receive, send)
        finally:
            semaphore.release()


async def _busy(send: Send) -> None:
    body = json.dumps({"detail": BUSY_MESSAGE}).encode()
    await send(
        {
            "type": "http.response.start",
            "status": 503,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                (b"cache-control", b"no-store"),
                (b"retry-after", b"5"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})
