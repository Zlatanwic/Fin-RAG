# Fin-Rag

本项目是一个基于rag技术的金融问答系统

**如果你想快速运行本项目，可以运行以下命令**

```bash
conda create -n finrag python=3.10
conda activate finrag、
pip install -r requirements.txt
python api_server.py
```
若成功，可以打开localhost:8000查看前端

## 前端（Vue3 + vue-bits + markstream-vue）

仓库内新增了 `frontend/`（Vite + Vue3），用于替换原先的 `static/index.html` 手写页面，并通过 `markstream-vue` **流式渲染 Markdown** 来模拟 AI 生成效果；UI 主按钮示例使用了 `vue-bits`（如 `GradientButton`）。

> 注意：npm 上的 `vue-bits@1.1.1` peer 依赖目前锁在 Vue2，直接 `npm install vue-bits` 会与 Vue3 冲突。
> 因此本项目采用 **按需拷贝（vendored）组件** 的方式接入（见 `frontend/src/components/vbits/GradientButton.vue`），用法与 vue-bits 的“按组件引入/按组件管理”一致。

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