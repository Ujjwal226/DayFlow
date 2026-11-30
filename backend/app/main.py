import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_v1_router
from app.core.config import settings, setup_logging
from app.core.middleware import SecurityHeadersMiddleware
from app.core.scheduler_runner import scheduler_runner
from app.schemas.health import RootResponse

# Initialize logging
setup_logging()
logger = logging.getLogger("dayflow.app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s in %s mode...", settings.APP_NAME, settings.APP_ENV)
    # Validate security settings at startup
    settings.validate_security()

    # Start background scheduler if enabled
    await scheduler_runner.start()

    yield

    # Stop scheduler and release advisory lock gracefully
    await scheduler_runner.stop()
    logger.info("Shutting down %s...", settings.APP_NAME)


def create_application() -> FastAPI:
    # Determine whether Swagger, ReDoc, and OpenAPI schema should be exposed
    if settings.ENABLE_DOCS is not None:
        docs_enabled = settings.ENABLE_DOCS
    else:
        # Auto: enabled in development/testing, disabled by default in production
        docs_enabled = settings.APP_ENV != "production"

    docs_url = "/docs" if docs_enabled else None
    redoc_url = "/redoc" if docs_enabled else None
    openapi_url = "/openapi.json" if docs_enabled else None

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        debug=settings.DEBUG,
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
        lifespan=lifespan,
    )

    # 1. Add Security Headers Middleware
    app.add_middleware(SecurityHeadersMiddleware)

    # 2. Configure CORS middleware
    origins = settings.BACKEND_CORS_ORIGINS
    if isinstance(origins, str):
        origins = [origins]

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Global Exception Handler
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled error processing request: %s %s", request.method, request.url)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "status": "error",
                "message": "Internal server error occurred.",
                "details": str(exc) if settings.DEBUG else None,
            },
        )

    # Root Endpoint
    @app.get(
        "/",
        response_model=RootResponse,
        status_code=status.HTTP_200_OK,
        summary="API Root",
        tags=["Root"],
    )
    def root() -> RootResponse:
        return RootResponse(
            app_name=settings.APP_NAME,
            version=settings.APP_VERSION,
            status="online",
            documentation="/docs" if docs_enabled else None,
        )

    # Include API Routers
    app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)

    return app


app = create_application()
