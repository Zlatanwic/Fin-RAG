import os
from dataclasses import dataclass
from pathlib import Path


def _get_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer") from exc


@dataclass(frozen=True)
class Settings:
    hf_endpoint: str = os.getenv("HF_ENDPOINT", "https://hf-mirror.com")
    api_host: str = os.getenv("API_HOST", "0.0.0.0")
    api_port: int = _get_int("API_PORT", 8000)
    static_dir: Path = Path(os.getenv("STATIC_DIR", "static"))

    data_dir: Path = Path(os.getenv("DATA_DIR", "data"))
    chunks_file: Path = Path(os.getenv("CHUNKS_FILE", "artifacts/chunks/chunks.jsonl"))
    metadata_file: Path = Path(os.getenv("METADATA_FILE", "artifacts/metadata/chunks.metadata.json"))
    db_file: Path = Path(os.getenv("DB_FILE", "artifacts/indexes/docs.db"))
    faiss_index_file: Path = Path(os.getenv("FAISS_INDEX_FILE", "artifacts/indexes/faiss.index"))
    bm25_index_file: Path = Path(os.getenv("BM25_INDEX_FILE", "artifacts/indexes/bm25.index"))
    result_file: Path = Path(os.getenv("RESULT_FILE", "outputs/result.json"))
    test_file: Path = Path(os.getenv("TEST_FILE", "test_100.xlsx"))

    embedding_model_name: str = os.getenv("EMBEDDING_MODEL_NAME", "BAAI/bge-m3")
    reranker_model_name: str = os.getenv("RERANKER_MODEL_NAME", "BAAI/bge-reranker-v2-m3")
    llm_model_name: str = os.getenv("LLM_MODEL_NAME", "deepseek-chat")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_base_url: str = os.getenv("LLM_BASE_URL", "https://api.deepseek.com")

    top_k_retrieval: int = _get_int("TOP_K_RETRIEVAL", 15)
    top_k_rerank: int = _get_int("TOP_K_RERANK", 3)
    chunk_size: int = _get_int("CHUNK_SIZE", 600)
    chunk_overlap: int = _get_int("CHUNK_OVERLAP", 150)
    embedding_batch_size: int = _get_int("EMBEDDING_BATCH_SIZE", 12)

    cors_allow_origins: tuple[str, ...] = tuple(
        origin.strip()
        for origin in os.getenv(
            "CORS_ALLOW_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000",
        ).split(",")
        if origin.strip()
    )


settings = Settings()
