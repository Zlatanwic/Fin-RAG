# Fin-Rag

## Brief intro

本项目是一个基于 rag 技术的金融问答系统

![思考](./assets/1.png)
![结果](./assets/2.png)

## QuickStart

**如果你想快速运行本项目，可以运行以下命令**

```bash
conda create -n finrag python=3.10
conda activate finrag
pip install -r requirements.txt
python api_server.py
```

若成功，可以打开 localhost:8000 查看前端

### 开发模式（推荐）

1. 先启动后端：

```bash
python api_server.py
```

2. 再启动前端（自带 `/api` 代理到 `http://localhost:8000`）：

```bash
cd frontend
npm install
npm run dev
```

访问 `http://localhost:5173`。

### 生产模式（构建到后端 static/）

执行构建会把产物输出到后端的 `static/` 目录（见 `frontend/vite.config.ts`），然后继续用 FastAPI 统一对外服务：

```bash
cd frontend
npm install
npm run build
```

之后访问 `http://localhost:8000`（由 `api_server.py` 挂载 `static/`）。

## Dev

如果你想基于本项目继续开发，parse_and_chunk.py,build_index.py,run_retrieval.py 三步走是核心的训练过程，可以进行后续的优化，也可以重新生成 db 文件以及索引文件

## Tech Stack

### Backend

- 核心框架：使用了 python+faskapi 框架
- 服务器: Uvicorn (ASGI 服务器)
- 数据处理: 使用 pdfplumber, python-docx, python-pptx, openpyxl 用于解析 PDF, Word, PPT, Excel 等多种格式的文档。使用 jieba 作为中文分词工具，用于 BM25 检索。
- ai 检索模型构建：
  - 深度学习框架: PyTorch, Transformers
  - Embedding 模型: BAAI/bge-m3 (通过 FlagEmbedding 调用)，用于将文本转化为向量。
  - 重排序模型 (Reranker): BAAI/bge-reranker-v2-m3，用于对检索结果进行精细排序。
  - 向量检索: FAISS (Facebook AI Similarity Search)，用于高效的向量相似度搜索。
  - 关键词检索: Rank_BM25，用于传统的稀疏检索（关键词匹配）。
- 最后引入了 LLM 大模型对 RAG 的回答做润色，提升可读性和通顺性

### Frontend

使用 vue3 组合式 api，并
通过 `markstream-vue` **流式渲染 Markdown** 来模拟 AI 生成效果；UI 主按钮示例使用了 `vue-bits`（如 `GradientButton`）。
也引入了 tailwindcss 来美化 ui

### 后续优化

- 使用更多的金融数据训练模型
- 使用性能更好的 ocr，分词器等等工具完善索引
- 等等...
