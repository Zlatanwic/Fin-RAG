import json
import os
import pickle

from config import settings

os.environ["HF_ENDPOINT"] = settings.hf_endpoint

import faiss
import jieba
import torch
from FlagEmbedding import BGEM3FlagModel
from rank_bm25 import BM25Okapi
from tqdm import tqdm

from app.index_contract import build_metadata, load_chunk_records
from app.storage import rebuild_docs_db

BATCH_SIZE = settings.embedding_batch_size
USE_FP16 = torch.cuda.is_available()
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


def main() -> None:
    print(f"运行设备: {DEVICE} (FP16: {USE_FP16})")
    print(f"读取切块文件: {settings.chunks_file}")

    records = load_chunk_records(settings.chunks_file)
    texts = [record.text for record in records]

    print(f"成功加载 {len(records)} 个 chunk")
    print("重建 docs.db 以同步 row_id / chunk_id 契约...")
    rebuild_docs_db(records, settings.db_file)

    settings.bm25_index_file.parent.mkdir(parents=True, exist_ok=True)
    settings.faiss_index_file.parent.mkdir(parents=True, exist_ok=True)
    settings.metadata_file.parent.mkdir(parents=True, exist_ok=True)

    print("构建 BM25 索引...")
    tokenized_corpus = [list(jieba.cut_for_search(text)) for text in tqdm(texts, desc="Jieba分词")]
    bm25 = BM25Okapi(tokenized_corpus)
    with settings.bm25_index_file.open("wb") as file_obj:
        pickle.dump(bm25, file_obj)
    print(f"BM25 索引已写入: {settings.bm25_index_file}")

    print("加载 BGE-M3 模型...")
    model = BGEM3FlagModel(settings.embedding_model_name, use_fp16=USE_FP16, device=DEVICE)
    embeddings = model.encode(
        texts,
        batch_size=BATCH_SIZE,
        max_length=1024,
        return_dense=True,
        return_sparse=False,
        return_colbert_vecs=False,
    )["dense_vecs"]
    print(f"向量 shape: {embeddings.shape}")

    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)
    faiss.write_index(index, str(settings.faiss_index_file))
    print(f"Faiss 索引已写入: {settings.faiss_index_file}")

    metadata = build_metadata(records)
    with settings.metadata_file.open("w", encoding="utf-8") as metadata_file:
        json.dump(metadata, metadata_file, ensure_ascii=False, indent=2)
    print(f"Metadata 已写入: {settings.metadata_file}")
    print("索引构建完成")


if __name__ == "__main__":
    main()
