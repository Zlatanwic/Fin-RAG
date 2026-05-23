from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import faiss
import jieba
import numpy as np
import torch
from FlagEmbedding import BGEM3FlagModel, FlagReranker

from app.schemas import Source
from app.storage import get_docs_by_row_ids, is_docs_db_compatible
from config import settings

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


@dataclass
class GlobalResources:
    model: BGEM3FlagModel | None = None
    reranker: FlagReranker | None = None
    index: faiss.Index | None = None
    bm25: Any = None
    startup_issues: list[str] = field(default_factory=list)


def get_startup_issues() -> list[str]:
    issues: list[str] = []
    if not is_docs_db_compatible(settings.db_file):
        issues.append(f"Docs database missing or incompatible: {settings.db_file}")
    if not settings.faiss_index_file.exists():
        issues.append(f"Faiss index file not found: {settings.faiss_index_file}")
    if not settings.bm25_index_file.exists():
        issues.append(f"BM25 index file not found: {settings.bm25_index_file}")
    if not settings.llm_api_key:
        issues.append("LLM_API_KEY is not configured; responses will fall back to retrieval snippets.")
    return issues


def ensure_retrieval_ready(resources: GlobalResources) -> None:
    if resources.model and resources.index and resources.bm25 and resources.reranker:
        return
    issue_text = "; ".join(resources.startup_issues) or "Retrieval resources are not fully loaded"
    raise RuntimeError(issue_text)


def retrieve_sources(query: str, resources: GlobalResources) -> list[Source]:
    ensure_retrieval_ready(resources)

    query_vector = resources.model.encode([query], return_dense=True)["dense_vecs"]
    _, indexes = resources.index.search(query_vector, settings.top_k_retrieval)
    dense_row_ids = indexes[0].tolist()

    tokenized = list(jieba.cut_for_search(query))
    scores = resources.bm25.get_scores(tokenized)
    sparse_row_ids = np.argsort(scores)[::-1][: settings.top_k_retrieval].tolist()

    candidate_row_ids = list(set(dense_row_ids + sparse_row_ids))
    docs_info = get_docs_by_row_ids(candidate_row_ids)

    pairs: list[list[str]] = []
    valid_row_ids: list[int] = []
    for row_id in candidate_row_ids:
        if row_id not in docs_info:
            continue
        text = str(docs_info[row_id]["text"])[:400]
        pairs.append([query, text])
        valid_row_ids.append(row_id)

    final_sources: list[Source] = []
    if not pairs:
        return final_sources

    rerank_scores = resources.reranker.compute_score(pairs)
    if isinstance(rerank_scores, float):
        rerank_scores = [rerank_scores]

    top_k_indices = np.argsort(rerank_scores)[-settings.top_k_rerank :][::-1]
    for item_index in top_k_indices:
        row_id = valid_row_ids[item_index]
        info = docs_info[row_id]
        final_sources.append(
            Source(
                chunk_id=str(info["chunk_id"]),
                doc_name=str(info["doc_name"]),
                text=str(info["text"]),
                score=float(rerank_scores[item_index]),
            )
        )
    return final_sources
