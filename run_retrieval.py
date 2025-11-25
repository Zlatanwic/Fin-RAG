import os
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
TEST_FILE = "test_100.xlsx" # 建议你手动重命名为 xlsx
RESULT_FILE = "result.json"
DB_FILE = "docs.db"         # 临时数据库文件
TOP_K_RETRIEVAL = 15
TOP_K_RERANK = 3
USE_FP16 = False
DEVICE = "cpu"

def load_test_data(filepath):
    """强制读取测试集"""
    print(f"📖 读取测试题: {filepath}")
    try:
        return pd.read_excel(filepath, engine='openpyxl')
    except:
        try:
            return pd.read_csv(filepath, encoding='utf-8')
        except:
            return pd.read_csv(filepath, encoding='gbk')

def init_database():
    """将 chunks.jsonl 写入 SQLite 数据库，避免占用内存"""
    if os.path.exists(DB_FILE):
        print("✅ 检测到已存在数据库 docs.db，跳过构建。")
        return

    print("mb 正在构建轻量级数据库 (docs.db) ...")
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS docs
                 (id INTEGER PRIMARY KEY, doc_name TEXT, text TEXT)''')
    
    # 读取 chunks.jsonl (逐行读取，不占内存)
    # 注意：这里假设 chunks.jsonl 的行号就是索引 ID (0, 1, 2...)
    # 这与 build_index.py 的逻辑是一致的
    count = 0
    batch_data = []
    
    with open("chunks.jsonl", "r", encoding="utf-8") as f:
        for idx, line in tqdm(enumerate(f), desc="写入数据库"):
            if not line.strip(): continue
            item = json.loads(line)
            # 我们用行号 idx 作为 ID，方便后续通过 Faiss ID 查找
            batch_data.append((idx, item['doc_name'], item['text']))
            
            if len(batch_data) >= 1000:
                c.executemany("INSERT INTO docs VALUES (?,?,?)", batch_data)
                conn.commit()
                batch_data = []
            count += 1
            
    if batch_data:
        c.executemany("INSERT INTO docs VALUES (?,?,?)", batch_data)
        conn.commit()
        
    conn.close()
    print(f"✅ 数据库构建完成，共 {count} 条数据。")

def get_texts_from_db(doc_ids):
    """从数据库批量获取文本"""
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    # sql 查询
    placeholders = ','.join('?' for _ in doc_ids)
    query = f"SELECT id, doc_name, text FROM docs WHERE id IN ({placeholders})"
    c.execute(query, doc_ids)
    
    results = {row[0]: {'doc_name': row[1], 'text': row[2]} for row in c.fetchall()}
    conn.close()
    return results

def main():
    print(f"🚀 启动超低内存检索 (DB模式)...")
    
    # 0. 准备数据库
    init_database()

    # 1. 读取问题
    df = load_test_data(TEST_FILE)
    print(f"✅ 读取到 {len(df)} 个问题")
    
    # 锁定列名
    id_col = "question_id"
    q_col = "question"
    
    queries = []
    q_ids = []
    for _, row in df.iterrows():
        # ID清洗
        raw = row[id_col]
        try:
            clean = str(int(float(raw)))
        except:
            clean = str(raw).strip()
        q_ids.append(clean)
        queries.append(str(row[q_col]).strip())

    # -------------------------------------------------------
    # 第一步：计算问题向量 (BGE-M3)
    # -------------------------------------------------------
    print("\n[1/3] 加载 BGE-M3 计算向量...")
    from FlagEmbedding import BGEM3FlagModel
    model = BGEM3FlagModel('BAAI/bge-m3', use_fp16=False, device=DEVICE)
    q_vecs = model.encode(queries, return_dense=True)["dense_vecs"]
    
    del model
    gc.collect()
    print("   --> BGE-M3 已卸载")

    # -------------------------------------------------------
    # 第二步：索引召回 (Faiss + BM25)
    # -------------------------------------------------------
    print("\n[2/3] 加载索引进行召回...")
    index = faiss.read_index("faiss.index")
    with open("bm25.index", "rb") as f: bm25 = pickle.load(f)
    jieba.initialize()
    
    candidates_map = [] # 存每道题的 [id1, id2, ...]
    
    for i, query in tqdm(enumerate(queries), total=len(queries), desc="召回中"):
        # Dense
        D, I = index.search(q_vecs[i].reshape(1, -1), TOP_K_RETRIEVAL)
        dense_ids = I[0].tolist()
        
        # Sparse
        tokenized = list(jieba.cut_for_search(query))
        scores = bm25.get_scores(tokenized)
        sparse_ids = np.argsort(scores)[::-1][:TOP_K_RETRIEVAL].tolist()
        
        # 合并去重
        candidates_map.append(list(set(dense_ids + sparse_ids)))

    del index
    del bm25
    del q_vecs
    gc.collect()
    print("   --> 索引已卸载")

    # -------------------------------------------------------
    # 第三步：数据库取数 + Rerank精排
    # -------------------------------------------------------
    print("\n[3/3] 加载 Reranker 进行精排...")
    from FlagEmbedding import FlagReranker
    reranker = FlagReranker('BAAI/bge-reranker-v2-m3', use_fp16=False)
    
    final_results = []
    
    for i, (qid, query) in tqdm(enumerate(zip(q_ids, queries)), total=len(queries), desc="精排中"):
        target_ids = candidates_map[i]
        
        # 🔥 关键：从数据库读取这几十条文本，不占内存
        docs_info = get_texts_from_db(target_ids)
        
        pairs = []
        valid_indices = []
        
        for doc_id in target_ids:
            if doc_id not in docs_info: continue
            # 截断文本防止爆内存
            text = docs_info[doc_id]['text'][:400]
            pairs.append([query, text])
            valid_indices.append(doc_id)
            
        knowledge_points = []
        if pairs:
            scores = reranker.compute_score(pairs)
            if isinstance(scores, float): scores = [scores]
            
            # 排序取 Top 3
            top_k = np.argsort(scores)[-TOP_K_RERANK:][::-1]
            
            for k in top_k:
                doc_id = valid_indices[k]
                info = docs_info[doc_id]
                # 格式化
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
        
    print("\n" + "="*40)
    print(f"🎉 终于成功了！结果保存在: {RESULT_FILE}")
    print(f"请重命名 test_100.csv 为 test_100.xlsx 以防万一。")
    print("="*40)

if __name__ == "__main__":
    main()