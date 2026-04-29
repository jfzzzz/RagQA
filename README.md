# RagQA — 知识库问答系统

基于检索增强生成（RAG）的企业知识库问答系统，支持文档上传、自动索引、语义检索和流式问答。

## 功能概览

| 阶段 | 功能 | 状态 |
|------|------|------|
| 0 | 项目脚手架、配置体系、健康检查 | ✅ |
| 1 | 知识库 CRUD、文档上传/删除/重新索引、切块与 Embedding | ✅ |
| 2 | SSE 流式问答、引用来源、会话管理 | ✅ |
| 3 | 历史消息回显、会话重命名/删除、检索调试、Embedding 可视化 | ✅ |
| 4 | BM25 + Dense 混合检索、RRF 融合、Rerank、Query Rewrite | 🔜 |
| 5 | Redis Worker、Settings 页面、Token 统计、Docker 部署 | 🔜 |
| 6 | Parent-Child 检索、多知识库、OCR、Agentic RAG | 🔜 |

## 技术栈

**后端** — Python 3.11+ / FastAPI / SQLAlchemy 2.0 / PostgreSQL / Alembic

**前端** — React 19 / TypeScript / Vite / TanStack Query / Tailwind CSS

**AI** — OpenAI 兼容 API（支持 chat_completions / responses / embeddings 多端点）

## 快速开始

### 前置条件

- Python 3.11+
- Node.js 18+ & pnpm
- PostgreSQL 15+
- Redis（可选，阶段5使用）

### 1. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，填入数据库连接和 AI API Key：

```env
DATABASE_URL=postgresql+psycopg://ragqa:ragqa@localhost:5432/ragqa
OPENAI_API_KEY=sk-xxx
# 或使用兼容端点：
COMPAT_LLM_API_KEY=your-key
COMPAT_EMBED_API_KEY=your-key
```

### 2. 配置 AI 模型

编辑 `config/ai.yaml`，配置 LLM 和 Embedding provider：

```yaml
providers:
  openai:
    api_style: openai
    api_key_env: OPENAI_API_KEY
    base_url: https://api.openai.com/v1

llm_models:
  chat_default:
    provider_key: openai
    endpoint: chat_completions
    model_name: gpt-4o-mini
    temperature: 0.2

embedding_models:
  embed_default:
    provider_key: openai
    endpoint: embeddings
    model_name: text-embedding-3-small
    dimensions: 1536
```

### 3. 初始化数据库

```bash
cd backend
pip install -e ".[dev]"
alembic upgrade head
```

### 4. 启动后端

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

### 5. 启动前端

```bash
cd frontend
pnpm install
pnpm dev
```

访问 http://localhost:5173

## 项目结构

```
RagQA/
├── backend/
│   ├── app/
│   │   ├── api/routes/        # API 路由
│   │   │   ├── chat.py         # SSE 流式问答
│   │   │   ├── conversations.py # 会话管理（含重命名/删除）
│   │   │   ├── documents.py    # 文档上传/删除/重新索引
│   │   │   ├── knowledge_bases.py
│   │   │   ├── retrieval.py    # 检索调试
│   │   │   └── ...
│   │   ├── core/               # 配置、异常、中间件
│   │   ├── models/             # SQLAlchemy 模型
│   │   ├── providers/          # AI Provider（LLM、Embedding）
│   │   ├── schemas/             # Pydantic 请求/响应模型
│   │   └── services/            # 业务逻辑层
│   ├── alembic/                # 数据库迁移
│   ├── config/ai.yaml          # AI 模型配置
│   └── tests/
├── frontend/
│   └── src/
│       ├── api/                # API 封装
│       ├── pages/              # 页面组件
│       │   ├── Chat/           # 聊天问答
│       │   ├── KnowledgeBases/ # 知识库管理 + 详情
│       │   ├── RetrievalDebug/ # 检索调试
│       │   └── Settings/       # 设置（占位）
│       ├── features/           # 业务组件
│       └── types/               # TypeScript 类型
├── config/ai.yaml              # AI Provider 与模型配置
└── docs/                       # 架构文档与测试数据
```

## API 接口

### 知识库

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/knowledge-bases` | 创建知识库 |
| GET | `/api/knowledge-bases` | 列表 |
| GET | `/api/knowledge-bases/{id}` | 详情 |

### 文档

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/documents` | 上传文档 |
| GET | `/api/documents` | 文档列表 |
| GET | `/api/documents/{id}` | 文档详情 |
| DELETE | `/api/documents/{id}` | 删除文档 |
| POST | `/api/documents/{id}/reindex` | 重新索引 |

### 会话

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/conversations` | 创建会话 |
| GET | `/api/conversations` | 会话列表 |
| PATCH | `/api/conversations/{id}` | 重命名会话 |
| DELETE | `/api/conversations/{id}` | 删除会话 |
| GET | `/api/conversations/{id}/messages` | 历史消息 |

### 聊天

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/chat/stream` | SSE 流式问答 |

### 检索调试

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/retrieval/debug` | 仅检索不调 LLM（需开启 `ENABLE_RETRIEVAL_DEBUG`） |
| GET | `/api/conversations/{id}/retrieval-logs` | 会话检索日志 |

## 环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `DATABASE_URL` | `postgresql+psycopg://ragqa:ragqa@localhost:5432/ragqa` | 数据库连接 |
| `OPENAI_API_KEY` | — | OpenAI API Key |
| `COMPAT_LLM_API_KEY` | — | 兼容 LLM 端点 Key |
| `COMPAT_EMBED_API_KEY` | — | 兼容 Embedding 端点 Key |
| `ENABLE_RETRIEVAL_DEBUG` | `false` | 开启检索调试接口 |
| `MAX_FILE_SIZE_MB` | `50` | 最大上传文件大小 |
| `RETRIEVAL_TOP_K` | `6` | 默认检索数量 |

## 开发

```bash
# 后端测试
cd backend && pytest

# 前端类型检查
cd frontend && npx tsc --noEmit

# 后端代码检查
cd backend && ruff check app/

# 前端构建
cd frontend && pnpm build
```

## License

Private — 内部使用