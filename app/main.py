"""The ClaimSurge web app: the API, and the built screens."""

from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from app import demo_answers, sample_data
from app.api import assistant, cases, claims_system, demo, policyholder
from app.api import decisions
from app.api import results
from app.connector import ClaimsSystem, connect, in_memory
from app.settings import local_mode
from app.store import working_store
from app.store.working_store import WorkingStore
from app.work import Work

SCREENS = Path(__file__).parent / "static"  # built from web/ by `npm run build`


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def create_app(
    local: bool,
    screens: Path = SCREENS,
    claims: ClaimsSystem | None = None,
    store: WorkingStore | None = None,
    now: Callable[[], datetime] = utc_now,
) -> FastAPI:
    """`now` is the app's clock, which decides when an assignment has ended. A check sets its own, so it never waits."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if claims is not None:
            await run_in_threadpool(sample_data.load_at_startup, claims)
        yield

    app = FastAPI(
        title="ClaimSurge", openapi_url=None, lifespan=lifespan, dependencies=[Depends(cases.only_who_may_open)]
    )
    app.state.claims = claims
    app.state.store = store
    app.state.now = now
    app.state.work = Work()
    app.state.control = demo_answers.Control(app.state.work)

    if not local:

        @app.middleware("http")
        async def require_sign_in(request: Request, call_next):
            # App Service adds this header after sign-in, and doesn't let visitors set it.
            if not request.headers.get("x-ms-client-principal-id"):
                return PlainTextResponse("Sign in to use ClaimSurge.", status_code=401)
            return await call_next(request)

    # Sends the screens' script and the data compressed, for the free plan's data limit. It leaves JPEG pictures
    # as they are. Level 6 makes the script as small as the highest level does, in less processor time.
    app.add_middleware(GZipMiddleware, compresslevel=6)

    app.include_router(demo.router, prefix="/api")
    app.include_router(claims_system.router, prefix="/api")
    app.include_router(cases.router, prefix="/api")
    app.include_router(decisions.router, prefix="/api")
    app.include_router(results.router, prefix="/api")
    app.include_router(assistant.router, prefix="/api")
    app.include_router(policyholder.router, prefix="/api")

    @app.get("/claims-system")
    def claims_system_screen() -> FileResponse:
        return FileResponse(screens / "index.html")

    app.mount("/", StaticFiles(directory=screens, html=True, check_dir=False), name="screens")
    return app


def build_app() -> FastAPI:
    """The app as it runs: made-up data in memory on your own machine, the databases on the hosted copy."""
    if local_mode():
        return create_app(True, claims=in_memory(), store=working_store.in_memory())
    return create_app(False, claims=connect(), store=working_store.connect())


app = build_app()
