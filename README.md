# Fin-RAG

一个基于 FastAPI + Vue 3 的金融问答 RAG 项目。当前版本已经完成前四批重构，并切换到 `uv` 作为 Python 依赖管理入口。

- LLM 密钥不再写死在源码里
- 配置集中在 `config.py`
- 在线服务拆成 `resources / retrieval / generation / storage`
- 离线脚本与在线服务共享同一套路径和模型配置
- `row_id / chunk_id / docs.db` 契约已统一
- 增加了 `/api/health` 和 `/api/chat` 的集成测试
- 历史产物已经迁移到 `artifacts/` 和 `outputs/`
- Python 依赖现在以 `pyproject.toml` 为唯一来源，由 `uv` 管理

## Project Layout

```text
E:/Fin-RAG
|- api_server.py                  # FastAPI 薄入口
|- config.py                      # 集中配置
|- pyproject.toml                 # uv 依赖定义
|- .python-version                # uv 默认 Python 版本
|- app/
|  |- index_contract.py           # chunk_id / row_id 元数据契约
|  |- resources.py                # 模型与索引生命周期
|  |- retrieval.py                # 混合检索与重排
|  |- generation.py               # LLM 生成与降级逻辑
|  |- storage.py                  # SQLite 契约与读取
|  |- schemas.py                  # API 数据模型
|- parse_and_chunk.py             # 文档解析与切块
|- build_index.py                 # 构建 BM25 / Faiss 索引并重建 docs.db
|- run_retrieval.py               # 离线检索脚本
|- tests/                         # 单测与集成测试
|- artifacts/
|  |- chunks/                     # chunks.jsonl
|  |- indexes/                    # docs.db / faiss.index / bm25.index
|  |- metadata/                   # metadata 文件
|  |- legacy/                     # 历史备份产物
|- outputs/                       # 离线结果文件
|- frontend/                      # Vue 3 前端
|  |- .npmrc                      # pnpm 在 exFAT 上使用 hoisted linker
|- assets/                        # README 配图等静态素材
|- static/                        # 前端构建产物（运行时生成）
```

## Requirements

- `uv`
- Node.js 18+
- 可访问模型下载源，或提前把模型缓存到本地

## Environment Setup

本地 CPU 默认环境：

```powershell
uv sync
```

云端 / GPU 扩展环境：

```powershell
uv sync --group yun --no-default-groups
```

说明：

- 默认 `uv sync` 会安装 `cpu` 依赖组，其中包含 `faiss-cpu`
- `yun` 组用于云端或 GPU 场景，包含 `faiss-gpu`、`paddleocr`、`paddlepaddle-gpu` 等附加依赖
- `requirements.txt` 和 `requirements-yun.txt` 现在仅作为历史参考，`pyproject.toml` 才是依赖来源

安装前端依赖：

```powershell
cd frontend
npm install
```

如果你使用 `pnpm`，仓库已经在 `frontend/.npmrc` 中设置了：

```ini
node-linker=hoisted
```

这样在 `E:` 盘这类 `exFAT` 文件系统上不会因为 symlink 不受支持而安装失败。

复制环境变量模板并按需设置：

```powershell
Copy-Item .env.example .env.local
```

当前项目没有自动加载 `.env.local`，请在启动前手动设置关键环境变量，例如：

```powershell
$env:LLM_API_KEY="your-api-key"
$env:LLM_BASE_URL="https://api.deepseek.com"
```

## Build Retrieval Artifacts

如果还没有索引文件，先准备原始文档并构建产物。

1. 将原始文档放入 `data/`
2. 执行切块：

```powershell
uv run python parse_and_chunk.py
```

默认输出：`artifacts/chunks/chunks.jsonl`

3. 构建索引和数据库：

```powershell
uv run python build_index.py
```

默认输出：

- `artifacts/indexes/docs.db`
- `artifacts/indexes/faiss.index`
- `artifacts/indexes/bm25.index`
- `artifacts/metadata/chunks.metadata.json`

4. 如需离线评测，执行：

```powershell
uv run python run_retrieval.py
```

默认输出：`outputs/result.json`

这些脚本都会读取 `config.py` 中定义的默认路径，以及你在环境变量里覆盖的值。

## Run Backend

```powershell
uv run python api_server.py
```

服务默认监听 `http://localhost:8000`

健康检查接口：

- `GET /api/health`
- `POST /api/chat`

如果索引、数据库或 `LLM_API_KEY` 缺失，启动日志和健康检查接口都会给出明确提示。

## Run Frontend

开发模式：

```powershell
cd frontend
npm run dev
```

访问 `http://localhost:5173`

生产构建：

```powershell
cd frontend
npm run build
```

构建产物会输出到根目录 `static/`，由 FastAPI 统一托管。

## Run Tests

运行后端单测和 API 集成测试：

```powershell
uv run python -m unittest discover -s tests -p "test_*.py"
```

## Refactor Status

已完成：

- 配置集中管理
- 硬编码密钥移除
- CORS 白名单收紧
- 启动检查与降级提示
- 在线服务模块拆分
- 离线脚本接入共享配置
- chunk / SQLite / Faiss 的 ID 契约统一
- 最小后端单测补齐
- `/api/health` 与 `/api/chat` 集成测试补齐
- 历史结果与备份文件迁移到专用目录
- Python 依赖切换到 `uv`
- pnpm 在 exFAT 上改为 `hoisted` linker

下一阶段建议继续做：

- 在联网环境下执行 `uv lock`
- 运行前端构建与交互验证
- 为前端补 API mock 和错误态测试
- 评估是否需要真正的流式响应而不是前端模拟流
- 清理根目录遗留的工具脚本并决定保留策略
