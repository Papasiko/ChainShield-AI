from fastapi import APIRouter, Request, Response, status

from app.core.readiness import check_dependencies

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/health", summary="Process health")
async def health(request: Request) -> dict[str, str]:
    settings = request.app.state.settings
    return {
        "status": "ok",
        "service": "chainshield-api",
        "environment": settings.app_env,
        "version": settings.app_version,
    }


@router.get("/ready", summary="Dependency readiness")
async def readiness(request: Request, response: Response) -> dict[str, object]:
    settings = request.app.state.settings
    checks = await check_dependencies(settings)
    is_ready = all(checks.values())
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "ready" if is_ready else "not_ready",
        "checks": checks,
    }
