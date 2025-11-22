import os
# 1. 强制开启镜像加速
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

import json
import pickle
import pandas as pd
import numpy as np
import faiss
import jieba
import torch
import gc
import sqlite3
from tqdm import tqdm
from FlagEmbedding import BGEM3FlagModel, FlagReranker
from huggingface_hub import snapshot_download

# ================= ⚡️ RTX 5090 满血配置 =================
TEST_FILE = "test_100.xlsx"
RESULT_FILE = "result.json"
DB_FILE = "docs.db"

TOP_K_RETRIEVAL = 100   # 召回 100 个
TOP_K_RERANK = 3        # 最终 Top 3

DEVICE = "cuda"
USE_FP16 = True         # 开启 FP16 加速模型推理

EMBED_MODEL_NAME = 'BAAI/bge-m3'
RERANK_MODEL_NAME = 'BAAI/bge-reranker-v2-m3'

# ================= 工具函数 =================

def load_test_data(filepath):
    print(f"📖 读取测试题: {filepath}")
    try:
        return pd.read_excel(filepath, engine='openpyxl')
    except:
        try:
            return pd.read_csv(filepath, encoding='utf-8')
        except:
            return pd.read_csv(filepath, encoding='gbk')

def init_database():
    if os.path.exists(DB_FILE):
        print("✅ 数据库 docs.db 已就绪。")
        return
    print("mb 正在构建数据库...")
    # ... (数据库构建代码省略，假设你已经有了，如果没了请把之前 build_index 里的拷过来) ...
    # 为节省篇幅，这里假设 docs.db 已经在 build_index 阶段生成好了
    # 如果你重新上传了数据，请务必运行一次 2_build_index.py

def get_texts_from_db(doc_ids):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    placeholders = ','.join('?' for _ in doc_ids)
    query = f"SELECT id, doc_name, text FROM docs WHERE id IN ({placeholders})"
    c.execute(query, doc_ids)
    results = {row[0]: {'doc_name': row[1], 'text': row[2]} for row in c.fetchall()}
    conn.close()
    return results

def sliding_window_score(reranker, query, doc_name, full_text):
    """滑动窗口打分"""
    MAX_LEN = 512 
    OVERLAP = 128
    title_tag = f"《{doc_name}》"
    
    if len(full_text) < 5: return -999
    
    if len(full_text) + len(query) < MAX_LEN:
        pair = [query, f"{title_tag} {full_text}"]
        score = reranker.compute_score([pair])
        return score[0] if isinstance(score, list) else score

    step = MAX_LEN - OVERLAP - len(title_tag) - 50
    if step <= 0: step = 200
    
    chunks = []
    for i in range(0, len(full_text), step):
        chunk_text = full_text[i : i + (MAX_LEN - len(title_tag) - 50)]
        if len(chunk_text) < 5: continue
        chunks.append([query, f"{title_tag} {chunk_text}"])
    
    if not chunks: return -999

    scores = reranker.compute_score(chunks)
    if isinstance(scores, float): scores = [scores]
    return max(scores)

def robust_download(repo_id):
    try:
        print(f"📥 正在下载/加载模型: {repo_id} ...")
        return snapshot_download(
            repo_id=repo_id, 
            ignore_patterns=["*.DS_Store", "imgs/*"], 
            local_files_only=False
        )
    except Exception as e:
        print(f"⚠️ 下载警告: {e}，尝试直接加载名称...")
        return repo_id

# ================= 主程序 =================

def main():
    print(f"🚀 启动云端 GPU 极速检索 (RTX 5090 满血版)...")
    
    # 检查数据库是否存在
    if not os.path.exists(DB_FILE):
        print("❌ 错误: docs.db 不存在！请先运行 2_build_index.py 生成数据库。")
        return

    df = load_test_data(TEST_FILE)
    
    id_col = "question_id" 
    q_col = "question"
    
    queries = []
    q_ids = []
    for _, row in df.iterrows():
        raw = row[id_col]
        try:
            clean = str(int(float(raw)))
        except:
            clean = str(raw).strip()
        q_ids.append(clean)
        queries.append(str(row[q_col]).strip())

    # ---------------------------------------------------
    # 1. BGE-M3 向量计算
    # ---------------------------------------------------
    print(f"\n⚡️ [1/3] 加载 Embedding 模型...")
    model_path = robust_download(EMBED_MODEL_NAME)
    embed_model = BGEM3FlagModel(model_path, use_fp16=USE_FP16, device=DEVICE)
    
    print("   >>> 计算问题向量...")
    q_vecs = embed_model.encode(queries, return_dense=True)["dense_vecs"]
    
    # 🔥🔥🔥 核心修复：强制转换为 float32 🔥🔥🔥
    # Faiss 不支持 float16，必须转！
    q_vecs = q_vecs.astype(np.float32)
    
    del embed_model
    torch.cuda.empty_cache()

    # ---------------------------------------------------
    # 2. 索引召回 (Recall) - 矩阵批量加速版
    # ---------------------------------------------------
    print(f"\n⚡️ [2/3] 加载索引 (TopK={TOP_K_RETRIEVAL})...")
    index = faiss.read_index("faiss.index")
    with open("bm25.index", "rb") as f: bm25 = pickle.load(f)
    jieba.initialize()
    
    candidates_map = []
    
    # A. 向量召回 (Faiss 批量搜索)
    print("   >>> Faiss 批量搜索中...")
    # 直接把所有问题的向量扔进去，一次算出所有结果！
    D, I = index.search(q_vecs, TOP_K_RETRIEVAL)
    
    # B. 关键词召回 & 合并
    print("   >>> BM25 搜索 & 结果合并...")
    for i, query in tqdm(enumerate(queries), total=len(queries)):
        # Dense 结果 (从矩阵里取)
        dense_ids = I[i].tolist()
        
        # Sparse 结果
        tokenized = list(jieba.cut_for_search(query))
        scores = bm25.get_scores(tokenized)
        sparse_ids = np.argsort(scores)[::-1][:TOP_K_RETRIEVAL].tolist()
        
        candidates_map.append(list(set(dense_ids + sparse_ids)))

    del index
    del bm25
    del q_vecs
    torch.cuda.empty_cache()

    # ---------------------------------------------------
    # 3. Rerank 精排 (Sliding Window)
    # ---------------------------------------------------
    print(f"\n⚡️ [3/3] 加载 {RERANK_MODEL_NAME} 进行深度精排...")
    rerank_path = robust_download(RERANK_MODEL_NAME)
    reranker = FlagReranker(rerank_path, use_fp16=USE_FP16) 
    
    final_results = []
    
    print("   >>> 开始滑动窗口重排序...")
    for i, (qid, query) in tqdm(enumerate(zip(q_ids, queries)), total=len(queries)):
        target_ids = candidates_map[i]
        docs_info = get_texts_from_db(target_ids)
        
        scored_docs = []
        
        for doc_id in target_ids:
            if doc_id not in docs_info: continue
            info = docs_info[doc_id]
            
            # 🌟 调用滑动窗口打分
            score = sliding_window_score(reranker, query, info['doc_name'], info['text'])
            scored_docs.append((doc_id, score))
            
        # 排序取 Top 3
        scored_docs.sort(key=lambda x: x[1], reverse=True)
        top_k = scored_docs[:TOP_K_RERANK]
        
        knowledge_points = []
        for doc_id, _ in top_k:
            info = docs_info[doc_id]
            clean_text = info['text'].replace("\n", " ").strip()
            content = f"【来源：{info['doc_name']}】 {clean_text}"
            knowledge_points.append(content[:1450])
        
        while len(knowledge_points) < 3:
            knowledge_points.append("暂无相关信息")
            
        final_results.append({
            "question_id": qid,
            "knowledge_points": knowledge_points
        })

    # 保存
    with open(RESULT_FILE, "w", encoding="utf-8") as f:
        json.dump(final_results, f, ensure_ascii=False, indent=2)
        
    print(f"🎉 满血版跑完！结果: {RESULT_FILE}")

if __name__ == "__main__":
    main()