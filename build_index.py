# 2_build_index.py - 优化版
# 优化点：
# 1. 修复中文分词BUG (引入jieba) -> 这一步决定了你关键词检索是否有效
# 2. 自动检测GPU -> 有显卡速度提升10倍
# 3. 内存优化 -> 避免重复存储冗余数据
import os
# 必须在 import FlagEmbedding 之前设置！
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
import json
import pickle
import numpy as np
import torch
import jieba
import faiss
from tqdm import tqdm

from rank_bm25 import BM25Okapi
from FlagEmbedding import BGEM3FlagModel
# 显存/内存优化配置
BATCH_SIZE = 12  # 显存如果大于8G可以改成 24 或 32
USE_FP16 = True if torch.cuda.is_available() else False
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

def main():
    print(f"🔥 运行设备: {DEVICE} (FP16: {USE_FP16})")

    # ================== 1. 读取数据 ==================
    print("正在读取 chunks.jsonl ...")
    chunks = []
    texts = []
    
    # 预加载jieba，防止首次分词卡顿
    jieba.initialize()

    with open("chunks.jsonl", "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip(): continue
            item = json.loads(line)
            chunks.append(item) # 直接存完整item
            texts.append(item["text"])
    
    print(f"✅ 成功加载 {len(chunks)} 个chunk")

    # ================== 2. BM25 稀疏索引 (关键修正) ==================
    print("正在构建 BM25 索引 (使用 jieba 分词)...")
    
    # 🚀 关键修正：使用jieba对中文进行分词
    # 只有分词后，BM25才能匹配到 "稳得利", "利率" 这种关键词
    tokenized_corpus = []
    for text in tqdm(texts, desc="Jieba分词"):
        tokenized_corpus.append(list(jieba.cut_for_search(text))) 

    bm25 = BM25Okapi(tokenized_corpus)

    # 保存 bm25 对象
    # 注意：这里不保存 texts 以节省 pickle 大小，检索时从 metadata.json 读文本
    with open("bm25.index", "wb") as f:
        pickle.dump(bm25, f)
    print("✅ BM25 索引构建完成 → bm25.index")

    # ================== 3. BGE-M3 Dense 向量索引 ==================
    print("正在加载 BGE-M3 模型 (请确保网络通畅或已下载模型)...")
    # 如果自动下载慢，可以手动下载模型文件夹，把 'BAAI/bge-m3' 改为本地路径
    model = BGEM3FlagModel('BAAI/bge-m3', use_fp16=USE_FP16, device=DEVICE)

    print("开始计算向量...")
    embeddings = model.encode(
        texts, 
        batch_size=BATCH_SIZE, 
        max_length=1024, # BGE-M3支持长文本，设长一点利用率更高
        return_dense=True, 
        return_sparse=False, # 咱们用 rank_bm25 做稀疏，这里关掉节省显存
        return_colbert_vecs=False
    )['dense_vecs']

    print(f"向量计算完成，形状：{embeddings.shape}")

    # ================== 4. 保存 Faiss 索引 ==================
    # BGE-M3 输出已经是归一化的，直接用 Inner Product (IP) 即可计算余弦相似度
    dim = embeddings.shape[1]
    index = faiss.IndexFlatIP(dim)
    index.add(embeddings)
    
    faiss.write_index(index, "faiss.index")
    print("✅ Faiss 索引构建完成 → faiss.index")

    # ================== 5. 保存 Metadata ==================
    # 这一步很重要，检索回来只有ID，需要查这个表找原文
    with open("metadata.json", "w", encoding="utf-8") as f:
        json.dump(chunks, f, ensure_ascii=False, indent=2)
    print("✅ Metadata 保存完成 → metadata.json")

    print("\n" + "="*30)
    print("🎉 索引构建全部完成！")
    print("接下来请编写检索脚本 (run.py) 使用这两个索引进行混合检索。")
    print("="*30)

if __name__ == "__main__":
    main()