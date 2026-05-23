import gc
import json
import os
import pickle

import pandas as pd
from tqdm import tqdm

from config import settings

os.environ["HF_ENDPOINT"] = settings.hf_endpoint

import faiss
import jieba
import numpy as np
from FlagEmbedding import BGEM3FlagModel, FlagReranker

from app.storage import ensure_docs_db, get_docs_by_row_ids

DEVICE = "cpu"


def load_test_data(filepath):
    print(f"读取测试文件: {filepath}")
    try:
        return pd.read_excel(filepath, engine="openpyxl")
    except Exception:
        try:
            return pd.read_csv(filepath, encoding="utf-8")
        except Exception:
            return pd.read_csv(filepath, encoding="gbk")


def main() -> None:
    ensure_docs_db(settings.chunks_file, settings.db_file)

    dataframe = load_test_data(settings.test_file)
    print(f"读取到 {len(dataframe)} 个问题")

    queries: list[str] = []
    question_ids: list[str] = []
    for _, row in dataframe.iterrows():
        raw = row["question_id"]
        try:
            clean = str(int(float(raw)))
        except Exception:
            clean = str(raw).strip()
        question_ids.append(clean)
        queries.append(str(row["question"]).strip())

    print("[1/3] 计算问题向量")
    model = BGEM3FlagModel(settings.embedding_model_name, use_fp16=False, device=DEVICE)
    query_vectors = model.encode(queries, return_dense=True)["dense_vecs"]
    del model
    gc.collect()

    print("[2/3] 执行召回")
    index = faiss.read_index(str(settings.faiss_index_file))
    with settings.bm25_index_file.open("rb") as file_obj:
        bm25 = pickle.load(file_obj)
    jieba.initialize()

    candidates_map: list[list[int]] = []
    for idx, query in tqdm(enumerate(queries), total=len(queries), desc="召回"):
        _, indexes = index.search(query_vectors[idx].reshape(1, -1), settings.top_k_retrieval)
        dense_row_ids = indexes[0].tolist()
        tokenized = list(jieba.cut_for_search(query))
        scores = bm25.get_scores(tokenized)
        sparse_row_ids = np.argsort(scores)[::-1][: settings.top_k_retrieval].tolist()
        candidates_map.append(list(set(dense_row_ids + sparse_row_ids)))

    del index
    del bm25
    del query_vectors
    gc.collect()

    print("[3/3] 执行重排")
    reranker = FlagReranker(settings.reranker_model_name, use_fp16=False)
    final_results = []
    for idx, (question_id, query) in tqdm(
        enumerate(zip(question_ids, queries)),
        total=len(queries),
        desc="重排",
    ):
        target_row_ids = candidates_map[idx]
        docs_info = get_docs_by_row_ids(target_row_ids)

        pairs: list[list[str]] = []
        valid_row_ids: list[int] = []
        for row_id in target_row_ids:
            if row_id not in docs_info:
                continue
            text = str(docs_info[row_id]["text"])[:400]
            pairs.append([query, text])
            valid_row_ids.append(row_id)

        knowledge_points: list[str] = []
        if pairs:
            scores = reranker.compute_score(pairs)
            if isinstance(scores, float):
                scores = [scores]
            top_k = np.argsort(scores)[-settings.top_k_rerank :][::-1]
            for item_index in top_k:
                row_id = valid_row_ids[item_index]
                info = docs_info[row_id]
                clean_text = str(info["text"]).replace("\n", " ").strip()
                chunk_id = str(info["chunk_id"])
                doc_name = str(info["doc_name"])
                knowledge_points.append(f"【{chunk_id}｜{doc_name}】{clean_text}"[:1450])

        while len(knowledge_points) < settings.top_k_rerank:
            knowledge_points.append("暂无相关信息")

        final_results.append({"question_id": question_id, "knowledge_points": knowledge_points})

    with settings.result_file.open("w", encoding="utf-8") as output:
        json.dump(final_results, output, ensure_ascii=False, indent=2)

    print(f"结果已写入: {settings.result_file}")


if __name__ == "__main__":
    main()
