from contextlib import asynccontextmanager

from fastapi import FastAPI, Response, status
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api import admin, auth, public, report, teacher
from app.core import kafka
from app.core.redis import redis_client
from app.db.session import engine

@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await kafka.stop()


app = FastAPI(title="Student Analytics API", version="0.1.0", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(teacher.router)
app.include_router(report.router)
app.include_router(public.router)


@app.get("/health", tags=["system"])
async def health(response: Response):
    checks = {}
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["db"] = "ok"
    except (SQLAlchemyError, OSError):
        checks["db"] = "unavailable"
    try:
        await redis_client.ping()
        checks["redis"] = "ok"
    except RedisError:
        checks["redis"] = "unavailable"
    healthy = all(v == "ok" for v in checks.values())
    if not healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "ok" if healthy else "degraded", **checks}
