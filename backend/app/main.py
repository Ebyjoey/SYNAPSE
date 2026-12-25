import asyncio
import json
import logging
import time
import uuid
from contextlib import asynccontextmanager

import jwt
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.api import ai, auth, investigations, platform, transactions
from app.config import get_settings
from app.database.db import Base, engine
from app.services import jobs, security
from app.services.events import hub
from app.services.seed import seed
from app.services.workflow import WorkflowError


class JsonLog(logging.Formatter):
    def format(self, record):
        entry = {
            "time": self.formatTime(record),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        entry.update({k: v for k, v in record.__dict__.items() if k in ("request_id", "status", "ms", "investigation_id")})
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)


handler = logging.StreamHandler()
handler.setFormatter(JsonLog())
logging.basicConfig(level=logging.INFO, handlers=[handler])
log = logging.getLogger("synapse")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.validate_production()
    if settings.database_url.startswith("sqlite"):  # PostgreSQL uses Alembic migrations
        Base.metadata.create_all(engine)
    hub.loop = asyncio.get_running_loop()
    seed()
    jobs.recover_interrupted()
    yield


app = FastAPI(
    title="SYNAPSE API", version="1.0.0", lifespan=lifespan, description="Simulated financial intelligence. Synthetic data only."
)
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origins.split(","), allow_methods=["*"], allow_headers=["*"])


def error(status: int, message: str, details=None) -> JSONResponse:
    return JSONResponse({"error": {"code": status, "message": message, "details": details}}, status_code=status)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start, rid = time.perf_counter(), uuid.uuid4().hex[:8]
    response = await call_next(request)
    log.info(
        "%s %s",
        request.method,
        request.url.path,
        extra={"request_id": rid, "status": response.status_code, "ms": round((time.perf_counter() - start) * 1000)},
    )
    response.headers["X-Request-ID"] = rid
    return response


@app.exception_handler(HTTPException)
async def http_error(_, exc: HTTPException):
    return error(exc.status_code, str(exc.detail))


@app.exception_handler(RequestValidationError)
async def validation_error(_, exc: RequestValidationError):
    details = [{"field": ".".join(map(str, e["loc"][1:])), "message": e["msg"]} for e in exc.errors()]
    return error(422, "Validation failed", jsonable_encoder(details))


@app.exception_handler(WorkflowError)
async def workflow_error(_, exc: WorkflowError):
    return error(409, str(exc))


@app.exception_handler(Exception)
async def unhandled(_, exc: Exception):
    log.exception("unhandled error")
    return error(500, "Internal server error")


for module in (auth, transactions, investigations, ai, platform):
    app.include_router(module.router, prefix="/api/v1")


@app.websocket("/api/v1/ws")
async def websocket(ws: WebSocket):
    """The token is sent as the first message so that it never appears in URLs or access logs."""
    await ws.accept()
    try:
        security.decode_token(await asyncio.wait_for(ws.receive_text(), 5))
        hub.clients.add(ws)
        while True:
            await ws.receive_text()
    except (jwt.PyJWTError, ValueError, TimeoutError):
        await ws.close(code=4401)
    except WebSocketDisconnect:
        pass
    finally:
        hub.clients.discard(ws)
