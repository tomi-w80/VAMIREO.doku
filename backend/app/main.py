import threading

from fastapi import Depends, FastAPI

from app import __version__
from app.api import (
    admin,
    admin_clients,
    client_record,
    clients,
    contacts,
    departments,
    directory,
    doc_categories,
    documentations,
    health,
    imports,
    mail,
    me,
    messages,
    organization,
    permissions,
    phones,
    profile,
    reports,
    speech,
    system,
)
from app.auth import mfa_router
from app.auth import router as auth
from app.auth.deps import require_doku
from app.core.concurrency import ConcurrencyLimitMiddleware
from app.core.config import get_settings
from app.core.logging import AccessLogMiddleware, configure_logging
from app.core.origin import OriginCheckMiddleware
from app.core.security_headers import SecurityHeadersMiddleware
from app.mail.version_notice import announce_in_background


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    docs = settings.enable_api_docs
    app = FastAPI(
        title="VAMIREO.doku – API",
        version=__version__,
        docs_url="/api/docs" if docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if docs else None,
    )
    app.add_middleware(OriginCheckMiddleware, public_url=settings.public_url)
    # Unterhalb von Protokoll und Sicherheits-Headern (die zuletzt hinzugefügte Middleware liegt
    # außen): Auch die Meldung 503 bekommt die Header und erscheint im Protokoll.
    app.add_middleware(
        ConcurrencyLimitMiddleware,
        limit=settings.db_pool_size,
        timeout=settings.request_queue_timeout_s,
    )
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(AccessLogMiddleware)
    for module in (
        health,
        auth,
        mfa_router,
        me,
        client_record,
        clients,
        contacts,
        documentations,
        doc_categories,
        admin,
        admin_clients,
        departments,
        directory,
        imports,
        organization,
        permissions,
        phones,
        mail,
        messages,
        profile,
        reports,
        speech,
        system,
    ):
        # VAMIREO.doku nur mit Doku-Rolle – serverseitig, nicht nur im Menü (Nr. 40)
        doku = module in (client_record, clients, documentations, phones, reports)
        dependencies = [Depends(require_doku)] if doku else []
        app.include_router(module.router, prefix="/api", dependencies=dependencies)
    app.include_router(health.info_router, prefix="/api")
    app.include_router(organization.public_router, prefix="/api")

    if settings.environment != "test":
        # Nach einem Update einmalig über die neue Version informieren (ADR 0008) –
        # im Hintergrund, damit der Start nie davon abhängt.
        @app.on_event("startup")
        def _announce_version() -> None:
            threading.Thread(target=announce_in_background, daemon=True).start()

        if settings.ldap == "ad":
            # AD-Konten regelmäßig mit der Gruppe abgleichen (Nr. 46)
            @app.on_event("startup")
            def _directory_sync() -> None:
                from app.auth.directory_sync import start_background_sync
                from app.db.session import get_sessionmaker

                start_background_sync(get_sessionmaker())

    return app


app = create_app()
