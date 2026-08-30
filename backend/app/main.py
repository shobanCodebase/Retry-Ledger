from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import decisions, events, metrics
from app.config import settings

app = FastAPI(title="Retry Ledger", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_allowed_origins.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(events.router)
app.include_router(decisions.router)
app.include_router(metrics.router)


@app.get("/health")
def health():
    return {"status": "ok", "env": settings.app_env}