"""Local FastAPI application. Run one worker on loopback."""

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi import Path as PathParam
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .ledger import Conflict
from .planner import Ollama
from .service import service

WEB = Path(__file__).resolve().parents[1] / "docs"
Run = Annotated[str, PathParam(pattern="^[a-f0-9]{32}$")]


class Shift(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    cap: int = Field(48, ge=1, le=120)
    goal: Literal["priority", "coverage", "interpret"] = "priority"
    brief: str = Field("", max_length=400)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    action: Literal["approve", "reject"]
    revision: int = Field(ge=0)


def create_app(root="runtime", model=None):
    @asynccontextmanager
    async def lifespan(app):
        async with service(root, model) as engine:
            app.state.engine = engine
            yield

    app = FastAPI(
        title="Dispatch Lab", version="1.0", lifespan=lifespan, docs_url="/api/docs", redoc_url=None
    )
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
    )

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        if request.method == "POST":
            if request.headers.get("origin") not in (None, str(request.base_url).rstrip("/")):
                return JSONResponse({"detail": "Use the local console"}, status_code=403)
            if request.headers.get("content-type", "").split(";")[0] != "application/json":
                return JSONResponse({"detail": "Use JSON"}, status_code=415)
        return await call_next(request)

    @app.exception_handler(Conflict)
    async def conflict(_, exc):
        return JSONResponse({"detail": str(exc)}, status_code=409)

    @app.exception_handler(KeyError)
    async def missing(_, exc):
        return JSONResponse({"detail": "Unknown run"}, status_code=404)

    @app.get("/")
    async def home():
        page = (WEB / "index.html").read_text(encoding="utf-8")
        return HTMLResponse(page.replace('data-engine="replay"', 'data-engine="api"'))

    @app.get("/assets/{file}")
    async def asset(file: Literal["app.js", "style.css", "replay.js"]):
        return FileResponse(WEB / "assets" / file)

    @app.get("/api/status")
    async def status():
        return {"model": model is not None, "service": "dispatch-lab"}

    @app.post("/api/shifts", status_code=201)
    async def start(data: Shift):
        if data.goal == "interpret" and not (model and data.brief.strip()):
            return JSONResponse(
                {"detail": "Configure Ollama and enter a preference."}, status_code=422
            )
        return await app.state.engine.start(data.cap, data.goal, data.brief)

    @app.get("/api/shifts/{run}")
    async def read(run: Run):
        return await app.state.engine.view(run)

    @app.post("/api/shifts/{run}/absence")
    async def absence(run: Run):
        return await app.state.engine.absence(run)

    @app.post("/api/shifts/{run}/review")
    async def review(run: Run, data: Decision):
        return await app.state.engine.decide(run, data.revision, data.action)

    return app


model_name = os.getenv("DISPATCH_MODEL")
app = create_app(model=Ollama(model_name) if model_name else None)
