"""The ClaimSurge web app: the API, and the built screens."""

import logging
import os
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from app import demo_answers, model_use, sample_data
from app.api import assistant, cases, claims_system, demo, policyholder
from app.api import decisions
from app.api import results, reviews, tour
from app.connector import ClaimsSystem, connect, in_memory
from app.decisions import home_approval
from app.settings import local_mode
from app.store import working_store
from app.store.working_store import WorkingStore
from app.work import Work

SCREENS = Path(__file__).parent / "static"  # built from web/ by `npm run build`

log = logging.getLogger(__name__)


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
        title="ClaimSurge", openapi_url=None, lifespan=lifespan,
        # In this order, so a refusal on a claim's address is logged before the header rule answers.
        dependencies=[Depends(cases.only_who_may_open), Depends(cases.only_a_named_person_changes)],
    )
    app.state.claims = claims
    app.state.store = store
    app.state.now = now
    app.state.work = Work(now, claims and (lambda case_id: home_approval(claims.claim(case_id)) is not None))
    app.state.control = demo_answers.Control(app.state.work)
    limit = float(os.environ.get(model_use.SETTING) or model_use.DAILY_LIMIT_USD)
    app.state.model_use = model_use.ModelUse(store, now, limit)

    @app.middleware("http")
    async def keep_model_use(request: Request, call_next):
        """Counts the model calls this request starts, and tells the screen when the agents have stopped."""
        model_use.current.set(app.state.model_use)
        response = await call_next(request)
        if request.url.path.startswith("/api/") and _agents_stopped(app.state.model_use):
            response.headers["x-claimsurge-model-limit"] = f"{app.state.model_use.limit_usd:.2f}"
        return response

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
    app.include_router(reviews.router, prefix="/api")
    app.include_router(policyholder.router, prefix="/api")
    app.include_router(tour.router, prefix="/api")

    @app.get("/claims-system")
    def claims_system_screen() -> FileResponse:
        return FileResponse(screens / "index.html")

    app.mount("/", StaticFiles(directory=screens, html=True, check_dir=False), name="screens")
    return app


def _agents_stopped(use: model_use.ModelUse) -> bool:
    try:
        return use.reached()
    except Exception:  # the store can't be read: the screen goes without the notice, and no agent starts
        log.exception("Couldn't read the day's model use.")
        return False


def build_app() -> FastAPI:
    """The app as it runs: made-up data in memory on your own machine, the databases on the hosted copy."""
    if local_mode():
        return create_app(True, claims=in_memory(), store=working_store.in_memory())
    return create_app(False, claims=connect(), store=working_store.connect())


app = build_app()
