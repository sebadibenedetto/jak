"""Punto de entrada FastAPI.

Ejecutar desde la carpeta backend/:
    uvicorn presentation.main:app --host 127.0.0.1 --port 8000
"""
from __future__ import annotations

import asyncio
import logging
import mimetypes
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from datetime import timedelta
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from domain.exceptions import AccessDeniedError, HardwareError, InvalidValueError, NotFoundError
from domain.ports import ISerialGateway
from infrastructure.config.settings import Settings, get_settings
from presentation.api.routers import appliances, auth, settings as settings_router, telemetry
from presentation.container import Container, build_container
from presentation.websockets import routes as websocket_routes

logger = logging.getLogger("central")
mimetypes.add_type("application/manifest+json", ".webmanifest")  # PWA: tipo correcto del manifest

MAINTENANCE_INTERVAL_S = 6 * 3600

# Errores de hardware → código HTTP. El "code" viaja intacto para que la UI muestre un mensaje humano.
HARDWARE_STATUS = {
    "ir_timeout": 408,
    "busy": 409,
    "ir_overflow": 422,
    "ir_too_long": 422,
    "ir_empty": 422,
    "disconnected": 503,
    "not_found": 503,
    "timeout": 504,
}


async def maintenance_loop(container: Container) -> None:
    """Tarea de fondo: purga el historial viejo para que la base no crezca sin límite."""
    while True:
        cutoff = container.clock.now() - timedelta(days=container.settings.history_retention_days)
        deleted = await asyncio.to_thread(container.readings.purge_older_than, cutoff)
        if deleted:
            logger.info("Mantenimiento: %d lecturas antiguas eliminadas", deleted)
        await asyncio.sleep(MAINTENANCE_INTERVAL_S)


def create_app(settings: Settings | None = None, gateway: ISerialGateway | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        container = build_container(settings, gateway)
        app.state.container = container

        async def on_status(info: dict[str, Any]) -> None:
            await container.hub.publish({"type": "device_status", **info})

        container.gateway.set_handlers(container.process_telemetry.execute, on_status)
        await container.gateway.start()
        maintenance = asyncio.create_task(maintenance_loop(container))
        logger.info("Central de Confort lista (puerto serie: %s)", settings.serial_port)
        try:
            yield
        finally:
            maintenance.cancel()
            with suppress(asyncio.CancelledError):
                await maintenance
            await container.gateway.stop()
            await container.notifier.aclose()
            container.database.close()

    app = FastAPI(title="Central de Confort y Salud Ambiental", version="1.0.0", lifespan=lifespan)

    if settings.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "DELETE"],
            allow_headers=["Content-Type"],
        )

    # ---- Traducción de errores de dominio a HTTP (la capa de dominio no conoce HTTP) ----
    @app.exception_handler(NotFoundError)
    async def _not_found(_: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse({"code": "not_found", "detail": str(exc)}, status_code=404)

    @app.exception_handler(InvalidValueError)
    async def _invalid(_: Request, exc: InvalidValueError) -> JSONResponse:
        return JSONResponse({"code": "invalid", "detail": str(exc)}, status_code=422)

    @app.exception_handler(AccessDeniedError)
    async def _denied(_: Request, exc: AccessDeniedError) -> JSONResponse:
        return JSONResponse({"code": "access_denied", "detail": str(exc)}, status_code=403)

    @app.exception_handler(HardwareError)
    async def _hardware(_: Request, exc: HardwareError) -> JSONResponse:
        return JSONResponse(
            {"code": exc.code, "detail": exc.detail}, status_code=HARDWARE_STATUS.get(exc.code, 502)
        )

    app.include_router(auth.router)
    app.include_router(telemetry.router)
    app.include_router(appliances.router)
    app.include_router(settings_router.router)
    app.include_router(websocket_routes.router)

    @app.get("/api/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    # ---- PWA compilada (npm run build) servida por el mismo backend: un solo origen ----
    dist = settings.frontend_dist
    if dist.is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str) -> FileResponse:
            candidate = (dist / path).resolve()
            if path and candidate.is_file() and dist.resolve() in candidate.parents:
                return FileResponse(candidate)  # manifest, íconos, service worker
            return FileResponse(dist / "index.html")  # rutas del cliente (/control, /ajustes)

    return app


app = create_app()
