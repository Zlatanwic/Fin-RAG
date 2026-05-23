from __future__ import annotations

import os
from contextlib import asynccontextmanager

from config import settings

# Must be set before importing model libraries.
os.environ["HF_ENDPOINT"] = settings.hf_endpoint

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.generation import generate_answer
from app.resources import cleanup_resources, initialize_resources, resources
from app.retrieval import DEVICE, retrieve_sources
from app.schemas import ChatRequest, ChatResponse, HealthResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_resources()
    yield
    cleanup_resources()


app = FastAPI(title="Financial RAG API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_allow_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse)
async def health_endpoint() -> HealthResponse:
    status = "ok"
    if resources.startup_issues:
        status = "degraded"
    if not resources.index or not resources.bm25 or not resources.reranker or not resources.model:
        status = "unhealthy"
    return HealthResponse(status=status, device=DEVICE, issues=resources.startup_issues)


@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest) -> ChatResponse:
    query = request.message.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    try:
        sources = retrieve_sources(query, resources)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    response_text = generate_answer(query, sources)
    return ChatResponse(response=response_text, sources=sources)


settings.static_dir.mkdir(parents=True, exist_ok=True)
app.mount("/", StaticFiles(directory=str(settings.static_dir), html=True), name="static")


if __name__ == "__main__":
    uvicorn.run(app, host=settings.api_host, port=settings.api_port)
