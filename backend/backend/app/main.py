from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.config import settings
from app.database.db import init_db
from app.routes import (
    auth,
    chat,
    dashboard,
    dataset,
    forecast,
    intelligence,
    recommendations,
    reports,
    risk,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="CYBERCRIME FORECAST AI",
    description="AI-Powered Cybercrime Prediction, Risk Analysis & Prevention System (Backend API)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=(
        r"^https://[a-zA-Z0-9-]+\.netlify\.app$|^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
        if settings.environment.lower() == "development"
        else r"^https://[a-zA-Z0-9-]+\.netlify\.app$"
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please check your request."},
    )


@app.get("/", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "CYBERCRIME FORECAST AI Backend"}


app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(dataset.router)
app.include_router(forecast.router)
app.include_router(risk.router)
app.include_router(intelligence.router)
app.include_router(recommendations.router)
app.include_router(reports.router)
app.include_router(chat.router)
