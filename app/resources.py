from __future__ import annotations

import gc
import pickle

import faiss
import jieba
from FlagEmbedding import BGEM3FlagModel, FlagReranker

from app.retrieval import DEVICE, GlobalResources, get_startup_issues
from config import settings


resources = GlobalResources()


def initialize_resources() -> GlobalResources:
    resources.startup_issues = get_startup_issues()
    print("Loading retrieval resources...")
    for issue in resources.startup_issues:
        print(f"Startup warning: {issue}")

    try:
        print("Loading embedding model...")
        resources.model = BGEM3FlagModel(settings.embedding_model_name, use_fp16=False, device=DEVICE)

        if settings.faiss_index_file.exists():
            print("Loading Faiss index...")
            resources.index = faiss.read_index(str(settings.faiss_index_file))

        if settings.bm25_index_file.exists():
            print("Loading BM25 index...")
            with settings.bm25_index_file.open("rb") as file_obj:
                resources.bm25 = pickle.load(file_obj)

        jieba.initialize()

        print("Loading reranker...")
        resources.reranker = FlagReranker(settings.reranker_model_name, use_fp16=False)
    except Exception as exc:
        resources.startup_issues.append(f"Failed to initialize retrieval resources: {exc}")
        print(f"Startup error: {exc}")

    return resources


def cleanup_resources() -> None:
    print("Releasing retrieval resources...")
    del resources.model
    del resources.reranker
    del resources.index
    gc.collect()
