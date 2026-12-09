"""AgentZero Platform API Main Application."""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .api.routes import router as api_router
from .api.auth_routes import router as auth_router
from .api.project_routes import router as project_router
from .services.scheduler import scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler.start()
    try:
        yield
    finally:
        await scheduler.stop()


app = FastAPI(
    title="AgentZero Autonomous SRE Platform",
    description="Autonomous multi-agent platform for monitoring, root cause analysis, self-healing, and controlled recovery.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(project_router, prefix="/api")

@app.get("/health")
def health():
    return {"status": "ok", "service": "agentzero-backend"}
