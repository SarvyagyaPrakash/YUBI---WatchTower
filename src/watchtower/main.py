"""FastAPI application factory and entrypoint for WatchTower."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from watchtower.api.routes.audits import router as audits_router
from watchtower.api.routes.phase_c import router as phase_c_router
from watchtower.api.routes.system import router as system_router
from watchtower.config import Settings, get_settings
from watchtower.infrastructure.redis.client import RedisClientManager
from watchtower.infrastructure.redis.streams import RedisStreamManager
from watchtower.infrastructure.sse import SseEventBus
from watchtower.persistence.database import DatabaseManager
from watchtower.policies.loader import load_policy_set
from watchtower.services.audit_service import AuditService
from watchtower.workflow.graph import WatchTowerAuditWorkflow


def create_app(
    settings: Settings | None = None,
    database_url_override: str | None = None,
    redis_url_override: str | None = None,
) -> FastAPI:
    """Construct and configure the FastAPI application."""
    cfg = settings or get_settings()
    db_url = database_url_override or cfg.database_url
    redis_url = redis_url_override or cfg.redis_url

    policy_set = load_policy_set(cfg.policy_path)
    db_manager = DatabaseManager(db_url)
    redis_manager = RedisClientManager(redis_url)
    streams = RedisStreamManager(redis_manager)
    sse_bus = SseEventBus()
    audit_service = AuditService(
        policy_set=policy_set,
        dataset_version=cfg.dataset_version,
    )
    workflow = WatchTowerAuditWorkflow(
        db=db_manager,
        policy_set=policy_set,
        dataset_version=cfg.dataset_version,
        sse_bus=sse_bus,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = cfg
        app.state.policy_set = policy_set
        app.state.db = db_manager
        app.state.redis_manager = redis_manager
        app.state.streams = streams
        app.state.sse_bus = sse_bus
        app.state.audit_service = audit_service
        app.state.workflow = workflow

        await redis_manager.connect()
        if db_url.startswith("sqlite"):
            await db_manager.create_tables()
        yield
        await redis_manager.close()
        await db_manager.dispose()

    app = FastAPI(
        title="WatchTower Safety Verification API",
        description=(
            "Differential Safety Verification & Adversarial Testing Framework "
            "for Autonomous AI Voice Agents."
        ),
        version="0.2.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Set state immediately for TestClient / non-lifespan contexts
    app.state.settings = cfg
    app.state.policy_set = policy_set
    app.state.db = db_manager
    app.state.redis_manager = redis_manager
    app.state.streams = streams
    app.state.sse_bus = sse_bus
    app.state.audit_service = audit_service
    app.state.workflow = workflow

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_exception_handler(
        _request: Request, _exc: SQLAlchemyError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "detail": "Persistence failure occurred; audit result was not recorded as PASS."
            },
        )

    app.include_router(system_router)
    app.include_router(audits_router)
    app.include_router(phase_c_router)
    return app


app = create_app()
