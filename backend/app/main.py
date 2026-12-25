from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core import scheduler
from app.core.config import settings
from app.core.csrf import CSRFMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler.start()
    yield
    scheduler.shutdown()


app = FastAPI(title="HR Tool API", version="0.1.0", lifespan=lifespan)

# Registered before CORSMiddleware so CORS ends up as the outermost layer
# (Starlette wraps in reverse registration order) — otherwise a request this
# middleware rejects would skip CORSMiddleware entirely and come back
# without CORS headers, which the browser would then treat as an opaque
# network error instead of a readable 403.
app.add_middleware(CSRFMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")
