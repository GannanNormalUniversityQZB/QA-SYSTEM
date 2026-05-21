# nlp-qa — 本地智能问答系统

基于 Flask + Ollama + ChromaDB 的本地 RAG 问答系统，支持知识库检索增强生成、大模型直接对话、会话管理、实时流式输出。

## 功能特性

- **智能问答** — 系统自动检索本地知识库，由大模型判断相关性并生成答案，无需手动切换模式
- **多文档支持** — 支持 .txt / .md / .pdf / .docx / .doc 格式
- **模型切换** — 支持 qwen3:8b（深度推理）和 qwen2.5:0.5b（快速响应）
- **实时流式** — 思考过程 + 答案逐 token 实时展示，支持折叠/展开
- **会话管理** — 多会话、置顶、重命名、删除，SQLite 持久化
- **引用来源** — RAG 模式下标注答案来源文档

## 环境要求

- Python 3.10
- [Ollama](https://ollama.com/) 已安装并启动
- Ollama 模型：`qwen3:8b`、`qwen2.5:0.5b`、`nomic-embed-text`

## 快速开始

```bash
# 1. 安装依赖
py -3.10 -m pip install -r requirements.txt

# 2. 确保 Ollama 已启动并安装所需模型
ollama pull qwen3:8b
ollama pull qwen2.5:0.5b
ollama pull nomic-embed-text

# 3. 将文档放入 docs/rag/ 目录

# 4. 启动应用(命令行或IDE)
py -3.10 app.py

# 5. 打开浏览器访问
# http://localhost:5000
```

## API 端点

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/ask` | 提交问题（非流式） |
| POST | `/api/ask/stream` | 提交问题（SSE 流式） |
| GET | `/api/models` | 可用模型列表 |
| POST | `/api/sessions` | 创建会话 |
| GET | `/api/sessions` | 会话列表 |
| GET | `/api/sessions/<id>` | 会话详情 |
| DELETE | `/api/sessions/<id>` | 删除会话 |
| PUT | `/api/sessions/<id>/pin` | 置顶/取消置顶 |
| PUT | `/api/sessions/<id>/rename` | 重命名会话 |
| POST | `/api/reindex` | 重建文档索引 |
| GET | `/api/health` | 健康检查 |

## 项目结构

```
nlp-qa/
├── app.py              # 入口
├── config.py           # 配置
├── src/
│   ├── routes/api.py   # API 路由
│   ├── session/        # 会话管理（SQLite）
│   ├── rag/            # RAG 引擎
│   └── llm/            # Ollama 封装
├── static/             # 前端静态资源
├── templates/          # HTML 模板
└── docs/
    ├── rag/            # 知识库文档
    ├── design/         # 需求文档
    └── report/         # 开发报告
```

## 技术栈

| 层次 | 技术 |
| --- | --- |
| Web 框架 | Flask 2.3 |
| 大模型 | Ollama + qwen3:8b / qwen2.5:0.5b |
| 嵌入模型 | nomic-embed-text (via Ollama) |
| 向量数据库 | ChromaDB |
| 会话存储 | SQLite |
| 文档解析 | PyPDF2 + python-docx |
| 前端 | Vanilla JS + marked.js |
