"""HTTP + SSE 入口，只綁 127.0.0.1。

POST /api/incidents/stream          開始調查，逐步回報（SSE）
GET  /api/incidents/{id}            讀取事件（含待審操作）
POST /api/incidents/{id}/decision   送出人工決定
"""

import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse

from .config import ROOT, Settings
from .runtime import ConflictError, Runtime
from .schemas import Decision, IncidentRequest

logger = logging.getLogger(__name__)


def sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def create_app(settings=None, runtime=None):
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app):
        app.state.runtime = runtime or Runtime(settings)
        yield
        if runtime is None:
            app.state.runtime.close()

    app = FastAPI(title="晨光外送 · 值班助理", lifespan=lifespan)

    @app.exception_handler(ConflictError)
    async def conflict(request, exc):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(KeyError)
    async def missing(request, exc):
        return JSONResponse(status_code=404, content={"detail": "找不到事件"})

    @app.get("/")
    def index():
        return FileResponse(ROOT / "web/index.html")

    @app.get("/health")
    def health():
        return {"mode": settings.mode, "checkpoint": settings.checkpoint}

    @app.post("/api/incidents")
    def start(request: IncidentRequest):
        try:
            return app.state.runtime.start(request)
        except Exception as exc:
            logger.error("Investigation failed: %s", type(exc).__name__)
            raise HTTPException(503, "調查失敗，未執行任何寫入") from exc

    @app.post("/api/incidents/stream")
    def stream(request: IncidentRequest):
        def events():
            try:
                for event in app.state.runtime.stream_new(request):
                    yield sse(event["event"], event["data"])
            except Exception as exc:
                logger.error("Stream failed: %s", type(exc).__name__)
                yield sse("failure", {"message": "調查失敗，未執行任何寫入"})

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache"},
        )

    @app.get("/api/incidents/{incident_id}")
    def snapshot(incident_id: str):
        return app.state.runtime.snapshot(incident_id)

    @app.post("/api/incidents/{incident_id}/decision")
    def decide(incident_id: str, decision: Decision):
        return app.state.runtime.decide(incident_id, decision)

    return app
