from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from pymongo.errors import PyMongoError

from app.attendance.router import router as attendance_router
from app.attendance.service import ensure_attendance_indexes
from app.config import Settings, get_settings
from app.database import check_database, create_mongo_client


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.mongo_client = None
        app.state.database = None

        try:
            if app_settings.mongodb_uri:
                client = create_mongo_client(app_settings.mongodb_uri)
                app.state.mongo_client = client
                app.state.database = client[app_settings.mongodb_database]

                await ensure_attendance_indexes(app.state.database)

            yield
        finally:
            if app.state.mongo_client is not None:
                await app.state.mongo_client.close()

    app = FastAPI(
        title="Fidger API",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.include_router(attendance_router)

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.get("/health/ready")
    async def readiness(request: Request):
        database = request.app.state.database

        if database is None:
            raise HTTPException(
                status_code=503,
                detail="Database is not configured",
            )

        try:
            await check_database(database)
        except PyMongoError:
            raise HTTPException(
                status_code=503,
                detail="Database is unavailable",
            ) from None

        return {"status": "ready", "database": "connected"}

    return app


app = create_app()
