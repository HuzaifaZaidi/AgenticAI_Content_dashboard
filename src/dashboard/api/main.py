"""FastAPI application: API routes and the static frontend.

One process serves both, so the browser and the API share an origin.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from dashboard.api.context import AppContext
from dashboard.api.errors import install_error_handlers
from dashboard.api.routes import router
from dashboard.api.sessions import RateLimiter, SessionStore
from dashboard.config import Settings, load_settings

ROOT = Path(__file__).resolve().parents[3]
WEB = ROOT / "web"

# Radix primitives (shadcn/ui) position their popovers with inline style
# attributes, so styles must allow inline declarations. Scripts stay
# same-origin only.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "frame-src 'self'; "
    "object-src 'none'; "
    "base-uri 'none'"
)


def create_app(
    settings: Settings | None = None,
    *,
    repository_factory=None,
    store=None,
    provider_factory=None,
    resolver_factory=None,
    generation_work=None,
) -> FastAPI:
    """Build the application.

    Dependencies are injectable so tests never touch the network, the
    developer's ``.env``, or a real SQLite file. The remaining parameters
    are wired in later tasks.
    """
    resolved_settings = settings or load_settings()

    app = FastAPI(
        title="Alma Content Studio",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.settings = resolved_settings
    app.state.sessions = SessionStore()
    app.state.rate_limiter = RateLimiter()
    app.state.context = AppContext.build(
        resolved_settings,
        repository_factory=repository_factory,
        store=store,
        provider_factory=provider_factory,
        resolver_factory=resolver_factory,
        generation_work=generation_work,
    )
    install_error_handlers(app)
    app.include_router(router)

    @app.middleware("http")
    async def security_and_rate_limit(request: Request, call_next):
        path = request.url.path
        response = None
        if path.startswith("/api") and path != "/api/health":
            client = request.client.host if request.client else "unknown"
            if not app.state.rate_limiter.allow(client):
                response = JSONResponse(
                    status_code=429,
                    content={
                        "error": {
                            "code": "rate_limited",
                            "message": "Too many requests. Try again shortly.",
                        }
                    },
                )
        if response is None:
            response = await call_next(request)
        response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        else:
            # Revalidate the HTML and assets so a stale stylesheet or script
            # can never outlive a deploy.
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    assets = WEB / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(WEB / "index.html")

    @app.get("/{full_path:path}")
    def frontend_fallback(full_path: str) -> FileResponse:
        """Client-side routes (React Router) all serve the same shell."""
        if full_path.startswith("api/") or full_path.startswith("assets/"):
            raise HTTPException(status_code=404, detail="Not found")
        entry = WEB / "index.html"
        if not entry.is_file():
            raise HTTPException(status_code=404, detail="Frontend not built")
        return FileResponse(entry)

    return app


app = create_app()
