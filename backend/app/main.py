"""FastAPI application factory."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.errors import register_error_handlers
from app.routers import auth, dashboard, defects, executions, exports, requirements, test_cases, users


def create_app() -> FastAPI:
    """Build the application with routers, CORS and error handlers."""
    app = FastAPI(title="TestPilot API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[get_settings().cors_origin],
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    register_error_handlers(app)

    for module in (auth, users, requirements, test_cases, executions, defects, dashboard, exports):
        app.include_router(module.router, prefix="/api/v1")

    @app.get("/health")
    def health() -> dict[str, str]:
        """Liveness probe."""
        return {"status": "ok"}

    return app


app = create_app()
