from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from v1.config import settings
from v1.api.routes import health, chat, documents

def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.PROJECT_NAME,
        openapi_url=f"{settings.API_V1_STR}/openapi.json",
        version="1.0.0",
        description="V1 Backend for Finance Intelligent Analyst"
    )

    # Set up CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include routers
    app.include_router(health.router, prefix=settings.API_V1_STR, tags=["Health"])
    app.include_router(chat.router, prefix=f"{settings.API_V1_STR}/chat", tags=["Chat"])
    app.include_router(documents.router, prefix=f"{settings.API_V1_STR}/documents", tags=["Documents"])
    
    return app

app = create_app()
