import os
# 1. 强制使用国内镜像，加速模型下载
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

import json
import pickle
import numpy as np
import faiss
import sqlite3
import jieba
from tqdm import tqdm
from FlagEmbedding import BGEM3FlagModel
from rank_bm25 import BM25Okapi
from huggingface_hub import snapshot_download

# ================= 配置参数 =================
# RTX 5090 显存充足，Batch Size 可以设大，加快速度
BATCH_SIZE = 256
DEVICE = "cuda"
USE_FP16 = True  # BGE-M3 支持 FP16 推理

INPUT_FILE = "chunks.jsonl"  # 上一步生成的切片文件
DB_FILE = "docs.db"          # SQLite 数据库文件
EMBED_MODEL_NAME = 'BAAI/bge-m3'

# ================= 核心函数 =================

def robust_download(repo_id):
    """下载模型的鲁棒封装"""
    try:
        print(f"📥 正在检查/下载模型: {repo_id}")
        return snapshot_download(repo_id, ignore_patterns=["*.DS_Store"], local_files_only=False)
    except Exception as e:
        print(f"⚠️ 模型下载网络波动，尝试本地加载: {e}")
        return repo_id

def init_jieba_financial_dict():
    """
    初始化分词器，注入金融专业词汇。
    防止 '非标资产' 被切分成 '非' '标' '资产'，导致检索失败。
    """
    print("📚 初始化金融词库...")
    # 这里列出赛题常见的高频金融术语
    financial_terms = [
        "非标资产", "理财产品", "净值型", "LPR", "MLF", "同业拆借", 
        "流动性风险", "资本充足率", "不良贷款率", "拨备覆盖率", 
        "公开市场操作", "逆回购", "结构性存款", "普惠金融", 
        "绿色信贷", "供应链金融", "甚至可以把赛题里的银行名加进去"
    ]
    for term in financial_terms:
        jieba.add_word(term)
    print(f"✅ 已注入 {len(financial_terms)} 个金融专业术语。")

def main():
    print(f"🚀 启动高性能索引构建...")
    
    # 0. 准备工作
    if not os.path.exists(INPUT_FILE):
        print(f"❌ 错误：找不到 {INPUT_FILE}。请先运行 parse_and_chunk.py！")
        return
        
    init_jieba_financial_dict()

    # 1. 构建 SQLite 数据库
    # 相比原来的代码，增加了 metadata 字段用于存储页码等信息
    print("📦 [1/4] 构建元数据数据库 (SQLite)...")
    if os.path.exists(DB_FILE): os.remove(DB_FILE)
    
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    # schema 设计：
    # chunk_id: 唯一标识
    # doc_name: 文件名 (用于过滤或显示来源)
    # text: 纯文本 (用于重排序)
    # metadata: JSON字符串 (存储页码、章节等额外信息)
    c.execute('''
        CREATE TABLE docs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chunk_id TEXT, 
            doc_name TEXT, 
            text TEXT,
            metadata TEXT
        )
    ''')
    
    texts_for_embedding = []  # 用于向量化
    texts_for_bm25 = []       # 用于BM25分词
    db_batch = []
    
    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        for line in tqdm(f, desc="解析数据"):
            if not line.strip(): continue
            try:
                item = json.loads(line)
                
                # 提取关键字段
                chunk_id = item.get('chunk_id', 'unknown')
                doc_name = item.get('doc_name', 'unknown')
                text = item.get('text', '')
                
                # 这里的 metadata 可以根据需要扩展，目前存整个 item 的副本
                # 如果你的 chunk 里有 'page_num'，它会自动被存进去
                metadata_str = json.dumps(item, ensure_ascii=False)
                
                texts_for_embedding.append(text)
                texts_for_bm25.append(text)
                
                db_batch.append((chunk_id, doc_name, text, metadata_str))
                
                # 批量写入数据库，防止内存溢出
                if len(db_batch) >= 5000:
                    c.executemany("INSERT INTO docs (chunk_id, doc_name, text, metadata) VALUES (?,?,?,?)", db_batch)
                    conn.commit()
                    db_batch = []
            except Exception as e:
                print(f"⚠️ 跳过损坏行: {e}")
                continue
    
    # 写入剩余数据
    if db_batch:
        c.executemany("INSERT INTO docs (chunk_id, doc_name, text, metadata) VALUES (?,?,?,?)", db_batch)
        conn.commit()
    
    # 创建索引加速查询
    c.execute('CREATE INDEX idx_chunk_id ON docs (chunk_id)')
    conn.close()
    print(f"✅ 数据库构建完成，共 {len(texts_for_embedding)} 条切片。")

    # 2. 构建 BM25 稀疏索引
    print("🔤 [2/4] 构建 BM25 索引 (结合金融词库)...")
    # 使用 cut_for_search 配合之前注入的金融词典
    tokenized_corpus = [list(jieba.cut_for_search(t)) for t in tqdm(texts_for_bm25, desc="Tokenizing")]
    bm25 = BM25Okapi(tokenized_corpus)
    
    with open("bm25.index", "wb") as f:
        pickle.dump(bm25, f)
    print("✅ BM25 索引保存完成。")
    
    # 释放内存
    del tokenized_corpus
    del texts_for_bm25

    # 3. 构建 Dense 向量索引
    print("🧠 [3/4] 加载 BGE-M3 模型...")
    model_path = robust_download(EMBED_MODEL_NAME)
    # 显式指定 device，防止跑到 CPU 上
    model = BGEM3FlagModel(model_path, use_fp16=USE_FP16, device=DEVICE)
    
    print(f"⚡️ [4/4] 计算向量 (Batch: {BATCH_SIZE})...")
    
    # BGE-M3 特性：支持 Dense, Sparse (Lexical), ColBERT (Multi-vector)
    # 为了比赛速度和显存平衡，我们这里只构建 Dense 索引
    # 如果你想进一步提分，可以开启 return_sparse=True 并构建额外的稀疏检索
    embeddings_dict = model.encode(
        texts_for_embedding, 
        batch_size=BATCH_SIZE, 
        max_length=1024, # 上调到 1024 以覆盖长文本
        return_dense=True, 
        return_sparse=False, 
        return_colbert_vecs=False
    )
    
    dense_vecs = embeddings_dict['dense_vecs']
    
    # 🔥 关键步骤：Faiss 只能接受 float32
    if dense_vecs.dtype != np.float32:
        dense_vecs = dense_vecs.astype(np.float32)
        
    print(f"   向量矩阵形状: {dense_vecs.shape}")

    # 4. 保存 Faiss
    print("💾 保存 Faiss 索引...")
    dim = dense_vecs.shape[1]
    
    # 使用 Inner Product (IP) 计算余弦相似度
    # 因为 BGE 模型输出的向量已经归一化了
    index = faiss.IndexFlatIP(dim) 
    index.add(dense_vecs)
    
    faiss.write_index(index, "faiss.index")
    
    print("\n🎉 索引构建全部完成！")
    print(f"- 数据库: {DB_FILE} (含元数据)")
    print(f"- 向量库: faiss.index (Size: {dim})")
    print(f"- 关键词库: bm25.index")

if __name__ == "__main__":
    main()