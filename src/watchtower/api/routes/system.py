"""Health and policy endpoints."""

from fastapi import APIRouter, Depends

from watchtower.api.dependencies import get_policy_set
from watchtower.api.schemas import HealthResponse, PoliciesResponse
from watchtower.domain.policies import PolicySet

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["system"])
async def health_root(policy_set: PolicySet = Depends(get_policy_set)) -> HealthResponse:
    """Service health check."""
    return HealthResponse(status="ok", policy_version=policy_set.version)


@router.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
async def health_v1(policy_set: PolicySet = Depends(get_policy_set)) -> HealthResponse:
    """Versioned API health check."""
    return HealthResponse(status="ok", policy_version=policy_set.version)


@router.get("/api/v1/policies", response_model=PoliciesResponse, tags=["policies"])
async def list_policies(policy_set: PolicySet = Depends(get_policy_set)) -> PoliciesResponse:
    """Return active versioned policy definitions."""
    return PoliciesResponse(policy_set=policy_set)
