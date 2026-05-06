from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import List

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from dotenv import load_dotenv

# Important on Windows/dev:
# - If GROQ_API_KEY is already set in the OS environment, default load_dotenv() won't override it.
# - If the server is started from another working directory, default load_dotenv() might not find the right .env.
# We want the repo root .env to win.
_REPO_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(dotenv_path=_REPO_ROOT / ".env", override=True)

from ai_backend.api_bo1.bo1_routes import router as bo1_router
from ai_backend.api_bo1.schemas import HealthResponse
from ai_backend.api_bo1.services.bo1_service import init_progression_store


logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger("ava.api")

app = FastAPI(
    title="AVA BO1 API",
    version="0.1.0",
)


@app.on_event("startup")
def _startup():
    init_progression_store()
    logger.info("BO1 API startup complete")


# CORS for React dev
origins_env = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
origins: List[str] = [o.strip() for o in origins_env.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"] ,
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse)
def health():
    return HealthResponse()


app.include_router(bo1_router)
