"""FastAPI dependency injection providers."""

from collections.abc import AsyncIterator

from fastapi import Request

from watchtower.config import Settings
from watchtower.domain.policies import PolicySet
from watchtower.persistence.database import DatabaseManager
from watchtower.persistence.repository import WatchTowerRepository
from watchtower.services.audit_service import AuditService


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[no-any-return]


def get_policy_set(request: Request) -> PolicySet:
    return request.app.state.policy_set  # type: ignore[no-any-return]


def get_audit_service(request: Request) -> AuditService:
    return request.app.state.audit_service  # type: ignore[no-any-return]


async def get_repository(request: Request) -> AsyncIterator[WatchTowerRepository]:
    db: DatabaseManager = request.app.state.db
    async with db.session() as session:
        yield WatchTowerRepository(session)
