from __future__ import annotations

import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router  # ✅ includes staging + all other routers

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
logging.basicConfig(level=LOG_LEVEL)

app = FastAPI(
    title="Personal Finance API",
    version="0.1.0",
)

# Create tables on startup (safe if already exist)
from app.db import engine
from app.models import Base
from app import models # noqa: F401
Base.metadata.create_all(bind=engine)

# CORS: in dev, allow local Next.js
origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:3011").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in origins if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ✅ Single router mount (includes staging router too)
app.include_router(api_router)

@app.get("/health")
def health():
    return {"status": "ok"}
