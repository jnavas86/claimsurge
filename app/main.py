"""The ClaimSurge web app: the API, and the built screens."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles

from app.api import demo
from app.settings import local_mode

SCREENS = Path(__file__).parent / "static"  # built from web/ by `npm run build`


def create_app(local: bool, screens: Path = SCREENS) -> FastAPI:
    app = FastAPI(title="ClaimSurge", openapi_url=None)

    if not local:

        @app.middleware("http")
        async def require_sign_in(request: Request, call_next):
            # App Service adds this header after sign-in, and doesn't let visitors set it.
            if not request.headers.get("x-ms-client-principal-id"):
                return PlainTextResponse("Sign in to use ClaimSurge.", status_code=401)
            return await call_next(request)

    app.include_router(demo.router, prefix="/api")
    app.mount("/", StaticFiles(directory=screens, html=True, check_dir=False), name="screens")
    return app


app = create_app(local_mode())
