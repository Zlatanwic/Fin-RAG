import os
# Set HF Mirror for China accessibility (Must be before importing transformers/other libs)
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

import json
import pickle
import sqlite3
import numpy as np
import faiss
import jieba
import torch
import gc
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from FlagEmbedding import BGEM3FlagModel, FlagReranker
import uvicorn

# ================= Configuration =================
DB_FILE = "docs.db"
FAISS_INDEX_FILE = "faiss.index"
BM25_INDEX_FILE = "bm25.index"
TOP_K_RETRIEVAL = 15
TOP_K_RERANK = 3
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# ================= Global State =================
class GlobalResources:
    model: Optional[BGEM3FlagModel] = None
    reranker: Optional[FlagReranker] = None
    index: Optional[faiss.Index] = None
    bm25 = None

resources = GlobalResources()

# ================= Models =================
class ChatRequest(BaseModel):
    message: str

class Source(BaseModel):
    doc_name: str
    text: str
    score: float

class ChatResponse(BaseModel):
    response: str
    sources: List[Source]

# ================= Helper Functions =================
def get_texts_from_db(doc_ids):
    """Batch retrieve texts from SQLite"""
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    placeholders = ','.join('?' for _ in doc_ids)
    query = f"SELECT id, doc_name, text FROM docs WHERE id IN ({placeholders})"
    c.execute(query, doc_ids)
    
    results = {row[0]: {'doc_name': row[1], 'text': row[2]} for row in c.fetchall()}
    conn.close()
    return results

# ================= Lifecycle Events =================
@asynccontextmanager
async def lifespan(app: FastAPI):
    print("🚀 Starting Server & Loading Models...")
    
    # 1. Load Embedding Model
    print("   [1/4] Loading BGE-M3...")
    # Ensure directory exists for model cache if needed, though usually handled by library
    resources.model = BGEM3FlagModel('BAAI/bge-m3', use_fp16=False, device=DEVICE)
    
    # 2. Load Faiss Index
    print("   [2/4] Loading Faiss Index...")
    if os.path.exists(FAISS_INDEX_FILE):
        resources.index = faiss.read_index(FAISS_INDEX_FILE)
    else:
        print(f"⚠️ Warning: {FAISS_INDEX_FILE} not found!")

    # 3. Load BM25
    print("   [3/4] Loading BM25 Index...")
    if os.path.exists(BM25_INDEX_FILE):
        with open(BM25_INDEX_FILE, "rb") as f:
            resources.bm25 = pickle.load(f)
    else:
        print(f"⚠️ Warning: {BM25_INDEX_FILE} not found!")
    
    jieba.initialize()

    # 4. Load Reranker
    print("   [4/4] Loading Reranker...")
    resources.reranker = FlagReranker('BAAI/bge-reranker-v2-m3', use_fp16=False)
    
    print("✅ All models loaded!")
    yield
    # Clean up resources if needed
    print("🛑 Shutting down...")
    del resources.model
    del resources.reranker
    del resources.index
    gc.collect()

app = FastAPI(title="Financial RAG API", lifespan=lifespan)

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ================= API Endpoints =================

@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    query = request.message.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    if not resources.model or not resources.index or not resources.bm25 or not resources.reranker:
        raise HTTPException(status_code=503, detail="Models not fully loaded")

    print(f"🔍 Processing query: {query}")

    # 1. Retrieval (Dense + Sparse)
    # Dense
    q_vec = resources.model.encode([query], return_dense=True)["dense_vecs"]
    D, I = resources.index.search(q_vec, TOP_K_RETRIEVAL)
    dense_ids = I[0].tolist()

    # Sparse
    tokenized = list(jieba.cut_for_search(query))
    scores = resources.bm25.get_scores(tokenized)
    sparse_ids = np.argsort(scores)[::-1][:TOP_K_RETRIEVAL].tolist()

    # Merge
    candidate_ids = list(set(dense_ids + sparse_ids))

    # 2. Fetch Content
    docs_info = get_texts_from_db(candidate_ids)
    
    pairs = []
    valid_indices = []
    
    for doc_id in candidate_ids:
        if doc_id not in docs_info: continue
        # Truncate for reranker
        text = docs_info[doc_id]['text'][:400]
        pairs.append([query, text])
        valid_indices.append(doc_id)

    # 3. Rerank
    final_sources = []
    if pairs:
        rerank_scores = resources.reranker.compute_score(pairs)
        if isinstance(rerank_scores, float): rerank_scores = [rerank_scores]
        
        # Top K
        top_k_indices = np.argsort(rerank_scores)[-TOP_K_RERANK:][::-1]
        
        for k in top_k_indices:
            doc_id = valid_indices[k]
            info = docs_info[doc_id]
            score = rerank_scores[k]
            
            final_sources.append(Source(
                doc_name=info['doc_name'],
                text=info['text'], # Return full text for UI to display
                score=float(score)
            ))

    # 4. Construct Response
    # Since we don't have an LLM, we construct a summary from the top result
    if final_sources:
        best_match = final_sources[0]
        response_text = f"根据检索结果，最相关的信息来自 **{best_match.doc_name}**：\n\n{best_match.text}"
    else:
        response_text = "抱歉，没有找到相关信息。"

    return ChatResponse(
        response=response_text,
        sources=final_sources
    )

# Serve static files (Frontend)
# We will create the 'static' directory and index.html next
if not os.path.exists("static"):
    os.makedirs("static")

app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
