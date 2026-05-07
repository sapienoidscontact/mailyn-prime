from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from backend.config import NICHE_LOCK_PASSWORD


class NicheGuardMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.method == "PUT" and request.url.path.startswith("/api/niche"):
            password = request.headers.get("X-Niche-Password", "")
            if password != NICHE_LOCK_PASSWORD:
                return JSONResponse(
                    {"detail": "Niche is locked. Correct password required."},
                    status_code=403,
                )
        return await call_next(request)
