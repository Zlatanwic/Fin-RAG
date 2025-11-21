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
from pathlib import Path

# ================= 配置 =================
TEST_FILE = "test_100.xlsx" 
RESULT_FILE = "result.json"
DB_FILE = "docs.db"         

# 关键调整：使用 Base 模型，显存占用减半，速度翻倍
RERANK_MODEL_NAME = 'BAAI/bge-reranker-base' 

TOP_K_RETRIEVAL = 20  # 保持较高的召回率
TOP_K_RERANK = 3
USE_FP16 = False
DEVICE = "cpu"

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
    """构建数据库"""
    if os.path.exists(DB_FILE):
        print("✅ 数据库 docs.db 已存在，跳过构建。")
        return

    print("mb 正在构建数据库 (docs.db) ...")
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS docs
                 (id INTEGER PRIMARY KEY, doc_name TEXT, text TEXT)''')
    
    batch_data = []
    with open("chunks.jsonl", "r", encoding="utf-8") as f:
        for idx, line in tqdm(enumerate(f), desc="写入数据库"):
            if not line.strip(): continue
            item = json.loads(line)
            batch_data.append((idx, item['doc_name'], item['text']))
            if len(batch_data) >= 1000:
                c.executemany("INSERT INTO docs VALUES (?,?,?)", batch_data)
                conn.commit()
                batch_data = []
            
    if batch_data:
        c.executemany("INSERT INTO docs VALUES (?,?,?)", batch_data)
        conn.commit()
    conn.close()
    print("✅ 数据库构建完成。")

def get_texts_from_db(doc_ids):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    placeholders = ','.join('?' for _ in doc_ids)
    query = f"SELECT id, doc_name, text FROM docs WHERE id IN ({placeholders})"
    c.execute(query, doc_ids)
    results = {row[0]: {'doc_name': row[1], 'text': row[2]} for row in c.fetchall()}
    conn.close()
    return results

def main():
    print(f"🚀 启动稳定提分版检索 (Base模型 + 文件名增强)...")
    
    init_database()
    df = load_test_data(TEST_FILE)
    
    # 锁定列名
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

    # [1/3] BGE-M3 (向量计算)
    print("\n[1/3] 加载 BGE-M3 计算向量...")
    from FlagEmbedding import BGEM3FlagModel
    model = BGEM3FlagModel('BAAI/bge-m3', use_fp16=False, device=DEVICE)
    q_vecs = model.encode(queries, return_dense=True)["dense_vecs"]
    del model
    gc.collect()

    # [2/3] 索引召回
    print("\n[2/3] 加载索引进行召回...")
    index = faiss.read_index("faiss.index")
    with open("bm25.index", "rb") as f: bm25 = pickle.load(f)
    jieba.initialize()
    
    candidates_map = []
    for i, query in tqdm(enumerate(queries), total=len(queries), desc="召回中"):
        # Dense
        D, I = index.search(q_vecs[i].reshape(1, -1), TOP_K_RETRIEVAL)
        dense_ids = I[0].tolist()
        # Sparse
        tokenized = list(jieba.cut_for_search(query))
        scores = bm25.get_scores(tokenized)
        sparse_ids = np.argsort(scores)[::-1][:TOP_K_RETRIEVAL].tolist()
        # 合并
        candidates_map.append(list(set(dense_ids + sparse_ids)))

    del index
    del bm25
    del q_vecs
    gc.collect()

    # [3/3] Rerank (Base模型)
    print(f"\n[3/3] 加载 {RERANK_MODEL_NAME} 进行精排...")
    from FlagEmbedding import FlagReranker
    # 自动下载 Base 模型 (约1GB，很快)
    reranker = FlagReranker(RERANK_MODEL_NAME, use_fp16=False)
    
    final_results = []
    
    for i, (qid, query) in tqdm(enumerate(zip(q_ids, queries)), total=len(queries), desc="精排中"):
        target_ids = candidates_map[i]
        docs_info = get_texts_from_db(target_ids)
        
        pairs = []
        valid_indices = []
        
        for doc_id in target_ids:
            if doc_id not in docs_info: continue
            info = docs_info[doc_id]
            
            # 🔥 关键优化：拼接文件名
            # 将 "2023年年报" 拼接到正文前，帮助模型识别年份和主体
            full_text_with_title = f"《{info['doc_name']}》 {info['text']}"
            
            # 截断：Base模型处理长度能力较弱，截断到 512 字符以防报错
            # 512字符通常包含了最核心的段落开头和文件名信息
            truncated_text = full_text_with_title[:512]
            
            pairs.append([query, truncated_text])
            valid_indices.append(doc_id)
            
        knowledge_points = []
        if pairs:
            # 计算分数
            scores = reranker.compute_score(pairs)
            if isinstance(scores, float): scores = [scores]
            
            # 排序取 Top 3
            top_k = np.argsort(scores)[-TOP_K_RERANK:][::-1]
            
            for k in top_k:
                doc_id = valid_indices[k]
                info = docs_info[doc_id]
                
                # 最终输出：保留原格式，加上来源标记
                clean_text = info['text'].replace("\n", " ").strip()
                content = f"【来源：{info['doc_name']}】 {clean_text}"
                knowledge_points.append(content[:1450])
        
        # 兜底
        while len(knowledge_points) < 3:
            knowledge_points.append("暂无相关信息")
            
        final_results.append({
            "question_id": qid,
            "knowledge_points": knowledge_points
        })

    # 保存
    with open(RESULT_FILE, "w", encoding="utf-8") as f:
        json.dump(final_results, f, ensure_ascii=False, indent=2)
        
    print(f"🎉 优化完成！Base模型处理完毕。结果: {RESULT_FILE}")

if __name__ == "__main__":
    main()