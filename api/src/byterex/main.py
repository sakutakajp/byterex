import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from byterex.api.routes import router
from byterex.control.controller import RobotController
from byterex.drivers.so101 import SO101Driver
from byterex.settings import Settings


def create_app(controller: RobotController | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        active_controller = controller
        if active_controller is None:
            settings = Settings()
            driver = SO101Driver(settings) if settings.so101_enabled else None
            active_controller = RobotController(
                driver, settings.poll_interval_seconds, settings.stale_after_seconds
            )

        application.state.controller = active_controller
        active_controller.start()
        try:
            yield
        finally:
            await asyncio.to_thread(active_controller.stop)

    application = FastAPI(title="Byterex API", lifespan=lifespan)
    application.include_router(router)
    return application


app = create_app()
