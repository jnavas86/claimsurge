"""The ClaimSurge web app: the API, and the built screens."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from app import sample_data
from app.api import claims_system, demo
from app.connector import ClaimsSystem, connect
from app.settings import local_mode

SCREENS = Path(__file__).parent / "static"  # built from web/ by `npm run build`


def create_app(local: bool, screens: Path = SCREENS, claims: ClaimsSystem | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if claims is not None:
            await run_in_threadpool(sample_data.load_at_startup, claims)
        yield

    app = FastAPI(title="ClaimSurge", openapi_url=None, lifespan=lifespan)
    app.state.claims = claims

    if not local:

        @app.middleware("http")
        async def require_sign_in(request: Request, call_next):
            # App Service adds this header after sign-in, and doesn't let visitors set it.
            if not request.headers.get("x-ms-client-principal-id"):
                return PlainTextResponse("Sign in to use ClaimSurge.", status_code=401)
            return await call_next(request)

    app.include_router(demo.router, prefix="/api")
    app.include_router(claims_system.router, prefix="/api")

    @app.get("/claims-system")
    def claims_system_screen() -> FileResponse:
        return FileResponse(screens / "index.html")

    app.mount("/", StaticFiles(directory=screens, html=True, check_dir=False), name="screens")
    return app


app = create_app(local_mode(), claims=connect())
