# RAG 知识库问答系统架构文档 V2

## 1. 文档信息

- 文档名称：RAG 知识库问答系统架构文档 V2
- 适用阶段：从 0 到 1 的学习型项目，同时保留演进到产品化原型的能力
- 文档目标：给出一套可以直接开工的技术方案，并确保覆盖 RAG 学习所需的关键知识面
- 当前范围：单用户本地开发优先，支持后续扩展为多知识库、多用户、多模型、多环境部署
- V2 修订重点：Embedding 接入改为可替换 Provider，对话模型改为 OpenAI 兼容配置，模型选择统一走配置文件和模型键

---

## 2. 项目目标

### 2.1 业务目标

构建一套完整的 RAG 知识库问答系统，至少覆盖以下能力：

1. 上传文档
2. 文档解析、切分、索引
3. 语义检索
4. 引用来源
5. 流式回答
6. 会话记录

### 2.2 学习目标

项目不仅要“能用”，还要能证明你掌握了以下能力：

1. `LLM API`：模型调用、Prompt 设计、流式输出、上下文管理
2. `Embeddings`：向量生成、索引重建、嵌入模型版本管理
3. `Retrieval`：Chunking、Dense Retrieval、Hybrid Retrieval、Rerank、引用绑定
4. `前后端联动`：上传进度、索引状态、流式渲染、来源跳转、会话持久化
5. `产品化`：任务队列、错误处理、日志、评测、成本监控、部署结构

### 2.3 非目标

第一阶段不追求以下内容：

1. 多租户权限系统
2. OCR 文档识别全覆盖
3. 复杂工作流编排平台
4. 企业级权限审计
5. 大规模分布式索引集群

这些能力放到后续扩展阶段更合理。

---

## 3. 总体架构

### 3.1 推荐架构

```mermaid
flowchart LR
    A[React Frontend] --> B[FastAPI API]
    B --> C[(PostgreSQL + pgvector)]
    B --> D[(Redis)]
    B --> E[Object Storage<br/>Local/MinIO/S3]
    D --> F[Index Worker]
    F --> C
    F --> E
    B --> G[AI Gateway / Provider Adapter]
    F --> G
    G --> H[LLM Provider<br/>OpenAI-compatible]
    G --> I[Embedding Provider<br/>OpenAI-compatible]
    B --> J[Config Loader<br/>config/ai.yaml + env]
    F --> J
```

### 3.2 架构原则

1. 关键链路自己实现，不把检索和引用全部托管给第三方
2. 先单体后拆分，先清晰后复杂
3. 先保证可观测性，再追求检索花样
4. 先做学习型 MVP，再做产品化增强
5. 优先选择“学习收益高、工程复杂度适中”的技术组合
6. Provider 接入走统一适配层，不在业务代码中硬编码某一家模型厂商
7. 模型选择使用“模型键 + 配置文件”，密钥走环境变量，避免把敏感信息写进仓库

### 3.3 核心设计结论

1. 前端采用 `React + TypeScript + Vite`
2. 后端采用 `FastAPI`
3. 元数据与向量索引统一放在 `PostgreSQL + pgvector`
4. 异步索引使用 `Redis + Worker`
5. 文件存储开发期本地化，后续切到 `MinIO/S3`
6. 回答默认使用 OpenAI `Responses API`，并通过适配层兼容 OpenAI 风格的 `/v1/chat/completions`
7. 向量生成默认使用 OpenAI `Embeddings API`，并通过适配层兼容 OpenAI 风格的 `/v1/embeddings`
8. Provider、Base URL、模型名、端点类型统一放到 `config/ai.yaml`
9. 运行时只使用 `provider_key`、`model_key` 做选择

---

## 4. 技术选型与理由

### 4.1 前端

| 组件 | 选型 | 理由 |
|---|---|---|
| 构建工具 | Vite | 启动快，适合学习和快速迭代 |
| 框架 | React | 生态成熟，便于处理流式渲染和复杂状态 |
| 语言 | TypeScript | 前后端接口约束更清晰 |
| UI | Tailwind CSS | 快速搭建页面，减少样式样板代码 |
| 数据请求 | TanStack Query | 请求缓存、重试、状态管理清晰 |
| 路由 | React Router | 轻量且足够 |
| 流式处理 | Fetch + ReadableStream | 比 WebSocket 更直接，足够支持聊天流 |

### 4.2 后端

| 组件 | 选型 | 理由 |
|---|---|---|
| Web 框架 | FastAPI | 类型友好，异步支持好，文档自动生成 |
| ORM | SQLAlchemy 2.x | 数据模型清晰，适合后续迁移 |
| 数据校验 | Pydantic | 与 FastAPI 配合自然 |
| 迁移工具 | Alembic | 便于管理数据库结构演化 |
| Provider 配置 | YAML + Pydantic Settings | 模型注册表清晰，便于环境切换和校验 |
| Token 统计 | tiktoken | 更接近真实模型 token 预算 |
| 流式输出 | StreamingResponse | 实现 SSE 或文本流都很方便 |

### 4.3 数据与存储

| 组件 | 选型 | 理由 |
|---|---|---|
| 主数据库 | PostgreSQL | 元数据、会话记录、日志统一管理 |
| 向量扩展 | pgvector | 学习成本低，方便和业务数据同库联查 |
| 缓存 / 队列 | Redis | 适合异步任务、去重锁、状态缓存 |
| 文件存储 | Local FS / MinIO / S3 | 开发到部署的平滑升级路径 |

### 4.4 AI 能力

| 能力 | 选型 | 理由 |
|---|---|---|
| LLM 接入协议 | OpenAI-compatible Adapter | 统一 `api_key`、`base_url`、模型名和请求格式 |
| 默认回答端点 | OpenAI Responses API | 官方能力完整，支持流式输出、工具调用演进空间大 |
| 兼容回答端点 | OpenAI 风格 `/v1/chat/completions` | 适配非 OpenAI 官方但兼容格式的服务 |
| Embedding 端点 | OpenAI 风格 `/v1/embeddings` | 对 Embedding Provider 做统一抽象 |
| 默认文本向量 | `text-embedding-3-small` 起步 | 成本较低，足以做学习型系统 |
| 高质量向量 | `text-embedding-3-large` 备选 | 召回不够时再升级 |
| 后续增强 | Rerank 模型或 Cross-Encoder | 解决“召回到了但排序不好”的问题 |

### 4.5 V2 的 AI 接入策略

V2 不再把“OpenAI”写死在业务实现里，而是统一采用 OpenAI 兼容的配置协议。

核心原则：

1. LLM 和 Embedding 都通过 `provider_key` 选择 Provider
2. Provider 都使用 OpenAI 风格的 `api_key` 与 `base_url`
3. 模型选择通过 `model_key` 完成，业务代码不直接硬编码模型名
4. 密钥只从环境变量读取，配置文件只保存 `api_key_env`
5. 对话默认优先走 `Responses API`，不支持时可切到 `chat_completions`
6. Embedding 统一通过 `/v1/embeddings` 抽象

推荐抽象：

1. `LLMProviderAdapter`
2. `EmbeddingProviderAdapter`
3. `ModelRegistry`
4. `AIConfigLoader`
5. `ChatGenerationService`
6. `EmbeddingService`

### 4.6 为什么不把第一版建在托管 Retrieval 之上

如果一开始就把文档上传、切块、索引、检索全部交给托管能力，你能更快得到 Demo，但学不到以下关键内容：

1. 文档切块为什么影响命中率
2. 为什么检索和生成要分层调试
3. 为什么引用来源需要后端强约束
4. 为什么向量检索日志是排查幻觉的关键证据
5. 为什么 Chunk 元数据设计会直接影响产品体验

因此，本项目应选择“自建 RAG 核心链路 + 托管模型 API”的混合策略。

---

## 5. 系统分层设计

### 5.1 前端层

前端负责：

1. 文档上传
2. 知识库管理
3. 聊天问答
4. 引用来源展示
5. 会话历史浏览
6. 检索调试面板
7. 索引任务状态查看

建议页面结构：

1. `/`：项目首页或重定向
2. `/knowledge-bases`：知识库列表
3. `/knowledge-bases/:id/documents`：文档管理页
4. `/chat/:conversationId`：聊天页
5. `/debug/retrieval/:conversationId`：检索调试页
6. `/settings`：模型、切块、检索参数配置页

核心前端组件：

1. `UploadPanel`
2. `DocumentTable`
3. `IndexJobStatusCard`
4. `ChatSidebar`
5. `MessageList`
6. `MessageComposer`
7. `StreamingAnswer`
8. `CitationList`
9. `CitationPreviewDrawer`
10. `RetrievalTracePanel`

### 5.2 API 层

API 层负责：

1. 接收上传
2. 管理会话
3. 发起聊天请求
4. 聚合检索结果
5. 返回流式输出
6. 管理任务状态
7. 提供调试接口

API 层不应做的事：

1. 不在请求线程里完成大文件解析和索引
2. 不把复杂检索逻辑写成无法复用的 Controller 内联代码
3. 不允许模型直接控制来源结构

### 5.3 异步任务层

异步任务层负责：

1. 文档解析
2. 文本清洗
3. 文档切块
4. Embedding 生成
5. 写入向量库
6. 重建索引
7. 文档删除后的索引清理

推荐设计：

1. API 入库任务记录
2. 将 `job_id` 投递到 Redis
3. Worker 拉取任务处理
4. 处理过程更新 `jobs` 状态
5. 失败时写错误原因并可重试

### 5.4 检索层

检索层负责：

1. Query 预处理
2. Query Embedding
3. Dense Retrieval
4. Hybrid Retrieval
5. Rerank
6. 上下文拼装
7. 引用编号分配

### 5.5 生成层

生成层负责：

1. 组合系统提示词
2. 组合检索上下文
3. 管控引用格式
4. 流式返回回答
5. 保存消息与日志

### 5.6 AI Provider 适配层

这一层是 V2 的关键变化，用来隔离业务逻辑和具体模型厂商。

职责：

1. 从 `config/ai.yaml` 加载 Provider 与模型注册表
2. 从环境变量解析 `api_key`
3. 基于 `provider_key` 和 `model_key` 构造请求
4. 统一处理 `base_url`、超时、重试、限流与错误映射
5. 对 LLM 区分 `responses` 与 `chat_completions`
6. 对 Embedding 统一抽象为 `embed(texts)` 批量接口
7. 返回统一领域对象，避免上层依赖第三方 SDK 返回结构

V2 推荐接口：

1. `ChatProvider.generate_stream(request) -> AsyncIterator[ChatEvent]`
2. `EmbeddingProvider.embed_texts(request) -> list[EmbeddingVector]`
3. `ModelRegistry.get_llm(model_key)`
4. `ModelRegistry.get_embedding(model_key)`

---

## 6. 模块拆解

## 6.1 文档上传模块

职责：

1. 接收文件
2. 校验格式和大小
3. 计算文件哈希
4. 存储原始文件
5. 创建文档记录
6. 触发索引任务

支持格式建议：

1. `pdf`
2. `docx`
3. `md`
4. `txt`

后续再加：

1. `html`
2. `csv`
3. `xlsx`
4. 图片 OCR 文档

关键校验：

1. 文件大小限制
2. MIME 类型校验
3. 扩展名白名单
4. 重复文件检测
5. 同名不同版本策略

### 6.2 文档解析模块

职责：

1. 将文件转成统一文本结构
2. 保留页码、标题、层级、段落边界
3. 生成标准化的文档节点列表

推荐解析策略：

| 文件类型 | 推荐工具 | 备注 |
|---|---|---|
| PDF | PyMuPDF | 页码和文本块信息较好 |
| DOCX | python-docx | 便于提取标题和段落 |
| Markdown | markdown-it-py 或自定义解析 | 方便保留标题层级 |
| TXT | 原样读取 | 再做清洗和段落划分 |

统一产出结构建议：

```json
{
  "document_id": "doc_xxx",
  "nodes": [
    {
      "node_id": "node_001",
      "page_no": 3,
      "section_path": ["第2章", "检索策略"],
      "text": "......",
      "block_type": "paragraph"
    }
  ]
}
```

### 6.3 文本清洗模块

职责：

1. 去除无意义空白
2. 合并断行
3. 标准化标点
4. 去除明显页眉页脚
5. 保留结构化定位信息

注意事项：

1. 不要过度清洗导致原始语义丢失
2. 不要把标题和正文全部拍平
3. 不要把页码位置信息清洗掉

### 6.4 切块模块

这是 RAG 学习价值最高的模块之一。

职责：

1. 根据结构切分内容
2. 控制 chunk 长度
3. 保留 overlap
4. 写入丰富元数据

推荐策略：

1. 先按标题和段落分段
2. 再按 token 预算合并或拆分
3. 对长段落按句子边界继续拆
4. 给 chunk 增加上下文 overlap

第一版建议参数：

1. 目标长度：约 `500-800 tokens`
2. Overlap：约 `80-120 tokens`
3. Top-K：先从 `5-8` 开始

每个 Chunk 必须包含的元数据：

1. `chunk_id`
2. `document_id`
3. `knowledge_base_id`
4. `chunk_index`
5. `page_no`
6. `section_path`
7. `char_start`
8. `char_end`
9. `token_count`
10. `content`
11. `source_label`
12. `content_hash`

### 6.5 Embedding 模块

职责：

1. 批量向量化 chunk
2. 控制批处理大小
3. 记录模型版本
4. 支持重建索引

关键设计：

1. 必须记录 `embedding_model_key` 与 `embedding_model_name`
2. 必须记录 `embedding_version`
3. 文档重切块后必须支持旧向量失效
4. 不同知识库应支持独立重建索引
5. V2 中 Embedding 记录应与 `chunk` 解耦，避免把向量直接塞进内容表
6. Embedding Provider 必须可通过 `provider_key` 和 `model_key` 切换

### 6.5.1 AI Provider 配置模块

职责：

1. 加载 `config/ai.yaml`
2. 校验 Provider 和模型配置是否合法
3. 将 `model_key` 解析为 `provider_key`、`model_name`、`endpoint`
4. 将 `api_key_env` 解析为运行时密钥
5. 向业务层暴露只读模型列表

设计要求：

1. 配置文件变更不应要求修改业务逻辑
2. 不同环境应允许用不同 `.env` 覆盖密钥
3. 前端设置页只展示模型键和展示名，不回传密钥

### 6.6 检索模块

第一阶段检索流程：

1. 用户问题向量化
2. 在 `pgvector` 中按知识库过滤
3. 召回 top-k chunks
4. 根据 token 预算拼装上下文

第二阶段增强：

1. 增加关键词检索 BM25
2. Dense + BM25 做 RRF 融合
3. 增加 Rerank

第三阶段增强：

1. Query Rewrite
2. 多轮会话 Query 压缩
3. Parent-Child Retrieval
4. Multi-Query Retrieval

### 6.7 引用模块

职责：

1. 将上下文 chunk 编号为 `S1`、`S2`、`S3`
2. 模型只能引用已分配来源
3. 将回答中的引用标记解析回 chunk
4. 前端可以点击来源定位原文

推荐上下文组织方式：

```text
[S1]
文档：RAG入门.pdf
页码：12
章节：2.3 Chunking
内容：......

[S2]
文档：向量检索实践.md
章节：3.1 Dense Retrieval
内容：......
```

生成提示应明确要求：

1. 回答必须基于给定来源
2. 引用只能使用 `[S1]` 这类编号
3. 如果来源不足以支持结论，要直接说明不知道

### 6.8 聊天与会话模块

职责：

1. 保存会话
2. 保存消息
3. 保存检索轨迹
4. 保存引用绑定关系
5. 对长会话做摘要压缩

核心问题：

1. 多轮对话时，当前问题是否独立可检索
2. 是否需要会话摘要
3. 是否要把历史问答也作为检索依据

推荐策略：

1. 第一版只对“当前问题”检索
2. 拼接少量最近消息帮助理解上下文
3. 当会话过长时生成 `conversation_summary`
4. 检索输入使用“当前问题 + 最近少量上下文 + 可选重写问题”
5. V2 中会话应允许配置默认知识库范围，并支持按请求覆盖检索范围

### 6.9 流式回答模块

职责：

1. 后端从模型 API 接收流
2. 转发给前端
3. 前端逐步渲染
4. 中途异常时优雅结束并标记失败状态

建议协议：

1. 后端返回 `text/event-stream`
2. 前端使用 `fetch` + `ReadableStream` 解析
3. 事件类型区分：
   - `message_start`
   - `token`
   - `citation`
   - `message_end`
   - `error`

### 6.10 调试与评测模块

这个模块对学习 RAG 非常重要，不能省略。

职责：

1. 展示检索到的 top-k chunks
2. 展示相似度分数
3. 展示 rerank 前后变化
4. 展示最终传给模型的上下文
5. 记录每次问答的耗时、token、成本

没有这个模块，你很难回答以下问题：

1. 是没召回到，还是召回到了但模型没用
2. 是切块太碎，还是 chunk 太长
3. 是检索差，还是 Prompt 差
4. 是答案错误，还是引用错误

---

## 7. 关键业务流程

### 7.1 上传与索引流程

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Frontend
    participant API as FastAPI
    participant DB as PostgreSQL
    participant FS as Object Storage
    participant Q as Redis Queue
    participant WK as Worker
    participant AI as AI Gateway
    participant EMB as Embedding Provider

    U->>FE: 选择文档并上传
    FE->>API: POST /documents
    API->>FS: 保存原文件
    API->>DB: 写 documents / jobs
    API->>Q: 推送 index job
    API-->>FE: 返回 document_id / job_id
    WK->>Q: 拉取任务
    WK->>FS: 读取原文件
    WK->>WK: 解析、清洗、切块
    WK->>AI: 按 model_key 选择 Embedding Provider
    AI->>EMB: 批量生成 embeddings
    WK->>DB: 写 chunks / chunk_embeddings / 状态
    WK->>DB: 更新 jobs 为 completed
    FE->>API: 轮询 job 状态
    API-->>FE: 返回 indexed
```

### 7.2 聊天问答流程

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Frontend
    participant API as FastAPI
    participant DB as PostgreSQL
    participant AI as AI Gateway
    participant LLM as LLM Provider

    U->>FE: 输入问题
    FE->>API: POST /chat/stream
    API->>DB: 写 user message
    API->>AI: query embedding
    API->>DB: 向量检索 top-k
    API->>API: 上下文拼装 + 来源编号
    API->>AI: 根据 llm_model_key 发起流式回答
    AI->>LLM: 发起流式回答
    LLM-->>AI: token stream
    AI-->>API: 统一事件流
    API-->>FE: SSE token stream
    API->>DB: 写 assistant message / citations / retrieval log
    FE->>FE: 增量渲染回答与来源
```

### 7.3 文档删除流程

1. 删除文档记录前先校验引用关系
2. 删除对象存储中的原文件
3. 删除 `chunks`
4. 更新知识库统计信息
5. 记录审计日志

第一版可先不做硬删除，改为软删除：

1. `documents.status = deleted`
2. 查询时过滤掉 `deleted`
3. 后台定时清理文件和向量

---

## 8. 数据模型设计

## 8.1 核心实体

1. Knowledge Base
2. Document
3. Chunk
4. Chunk Embedding
5. Retrieval Profile
6. Job
7. Conversation
8. Conversation Scope
9. Message
10. Citation
11. Retrieval Log
12. App Setting

### 8.2 表结构建议

#### `knowledge_bases`

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid | 主键 |
| name | varchar | 知识库名称 |
| description | text | 描述 |
| status | varchar | active / archived |
| created_at | timestamptz | 创建时间 |
| updated_at | timestamptz | 更新时间 |

#### `documents`

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid | 主键 |
| knowledge_base_id | uuid | 所属知识库 |
| filename | varchar | 原始文件名 |
| file_ext | varchar | 扩展名 |
| mime_type | varchar | MIME |
| file_size | bigint | 文件大小 |
| file_hash | varchar | 去重用哈希 |
| storage_path | varchar | 存储路径 |
| parse_status | varchar | pending / processing / completed / failed |
| index_status | varchar | pending / processing / completed / failed |
| error_message | text | 失败原因 |
| created_at | timestamptz | 创建时间 |
| updated_at | timestamptz | 更新时间 |

#### `chunks`

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid | 主键 |
| knowledge_base_id | uuid | 所属知识库 |
| document_id | uuid | 所属文档 |
| chunk_index | int | chunk 顺序 |
| page_no | int | 页码 |
| section_path | jsonb | 章节路径 |
| token_count | int | token 数 |
| content | text | chunk 文本 |
| content_preview | text | 预览片段 |
| source_label | varchar | UI 展示来源名 |
| created_at | timestamptz | 创建时间 |

建议索引：

1. `(knowledge_base_id)`
2. `(document_id)`
3. `(document_id, chunk_index)`

#### `chunk_embeddings`

V2 中将“内容”和“向量实例”解耦，支持一个 chunk 对应多套 embedding。

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid | 主键 |
| chunk_id | uuid | 所属 chunk |
| knowledge_base_id | uuid | 冗余所属知识库，方便过滤 |
| provider_key | varchar | Embedding Provider 键 |
| model_key | varchar | 配置文件中的 Embedding 模型键 |
| model_name | varchar | 实际调用模型名 |
| api_base_url | varchar | 调用时使用的 OpenAI 兼容地址快照 |
| embedding_version | int | 向量版本 |
| vector_dim | int | 向量维度 |
| embedding | vector | 向量列 |
| is_active | boolean | 是否当前生效 |
| created_at | timestamptz | 创建时间 |

建议索引：

1. `(chunk_id)`
2. `(knowledge_base_id, is_active)`
3. `(provider_key, model_key, embedding_version)`
4. `ivfflat` 或 `hnsw` 向量索引

#### `retrieval_profiles`

用于把检索策略和模型选择做成可切换配置，而不是散落在代码常量里。

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid | 主键 |
| profile_key | varchar | 配置键，例如 `default_dense` |
| name | varchar | 展示名称 |
| embedding_model_key | varchar | 查询向量使用的模型键 |
| top_k | int | 检索数量 |
| use_hybrid | boolean | 是否启用 Hybrid |
| use_rerank | boolean | 是否启用 Rerank |
| rerank_model_key | varchar | Rerank 模型键 |
| max_context_tokens | int | 最终上下文预算 |
| is_default | boolean | 是否默认策略 |
| created_at | timestamptz | 创建时间 |
| updated_at | timestamptz | 更新时间 |

#### `jobs`

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid | 主键 |
| job_type | varchar | index / reindex / delete |
| target_type | varchar | document / kb |
| target_id | uuid | 目标对象 |
| status | varchar | pending / running / completed / failed |
| progress | int | 0-100 |
| attempts | int | 重试次数 |
| error_message | text | 错误信息 |
| started_at | timestamptz | 开始时间 |
| finished_at | timestamptz | 结束时间 |
| created_at | timestamptz | 创建时间 |

#### `conversations`

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid | 主键 |
| default_knowledge_base_id | uuid | 默认知识库，可为空 |
| llm_model_key | varchar | 当前会话默认对话模型键 |
| title | varchar | 会话标题 |
| summary | text | 会话摘要 |
| created_at | timestamptz | 创建时间 |
| updated_at | timestamptz | 更新时间 |

#### `conversation_scopes`

如果后续支持跨知识库检索，不必重构 `conversations` 主表。

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid | 主键 |
| conversation_id | uuid | 所属会话 |
| knowledge_base_id | uuid | 可检索知识库 |
| scope_order | int | 范围顺序 |
| created_at | timestamptz | 创建时间 |

#### `messages`

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid | 主键 |
| conversation_id | uuid | 所属会话 |
| role | varchar | user / assistant / system |
| content | text | 消息正文 |
| status | varchar | streaming / completed / failed |
| provider_key | varchar | 使用的 LLM Provider |
| model_key | varchar | 配置文件中的模型键 |
| prompt_tokens | int | 输入 token |
| completion_tokens | int | 输出 token |
| latency_ms | int | 时延 |
| model_name | varchar | 使用的模型 |
| api_base_url | varchar | 调用时使用的 OpenAI 兼容地址快照 |
| created_at | timestamptz | 创建时间 |

#### `citations`

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid | 主键 |
| message_id | uuid | assistant message |
| chunk_id | uuid | 引用的 chunk |
| citation_order | int | 显示顺序 |
| quoted_text | text | 可选引用片段 |

#### `retrieval_logs`

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid | 主键 |
| message_id | uuid | 关联 assistant 消息 |
| query_text | text | 检索查询 |
| scope_kb_ids | jsonb | 本次检索命中的知识库范围 |
| retrieval_profile_key | varchar | 检索配置键 |
| embedding_provider_key | varchar | Query Embedding Provider |
| query_model_key | varchar | Query Embedding 模型键 |
| query_embedding_model | varchar | 查询向量模型 |
| retrieval_strategy | varchar | dense / hybrid / rerank |
| top_k_raw | jsonb | 原始召回结果 |
| top_k_final | jsonb | 最终给模型的结果 |
| created_at | timestamptz | 创建时间 |

### 8.3 后续可扩展表

1. `document_versions`
2. `query_rewrite_logs`
3. `evaluation_sets`
4. `evaluation_runs`
5. `api_usage_logs`
6. `prompt_templates`
7. `provider_usage_snapshots`

---

## 9. API 设计

## 9.1 知识库接口

### `POST /api/knowledge-bases`

创建知识库。

请求体：

```json
{
  "name": "RAG 学习资料",
  "description": "用于学习检索增强生成"
}
```

### `GET /api/knowledge-bases`

获取知识库列表。

### `GET /api/knowledge-bases/{id}`

获取知识库详情和统计信息。

---

## 9.2 文档接口

### `POST /api/documents`

上传文档并触发索引。

表单字段：

1. `knowledge_base_id`
2. `file`

返回示例：

```json
{
  "document_id": "doc_123",
  "job_id": "job_123",
  "status": "pending"
}
```

### `GET /api/documents`

按知识库列出文档。

### `GET /api/documents/{id}`

获取文档详情。

### `DELETE /api/documents/{id}`

删除文档。

### `POST /api/documents/{id}/reindex`

重新索引文档。

---

## 9.3 任务接口

### `GET /api/jobs/{id}`

获取任务状态。

返回字段建议：

```json
{
  "id": "job_123",
  "status": "running",
  "progress": 55,
  "error_message": null
}
```

---

## 9.4 会话接口

### `POST /api/conversations`

创建新会话。

请求体建议支持：

1. `default_knowledge_base_id`
2. `llm_model_key`
3. `scope_ids`

### `GET /api/conversations`

获取会话列表。

### `GET /api/conversations/{id}`

获取会话详情。

### `GET /api/conversations/{id}/messages`

获取历史消息。

---

## 9.5 问答接口

### `POST /api/chat/stream`

发起流式问答。

请求体示例：

```json
{
  "conversation_id": "conv_123",
  "scope_ids": ["kb_123"],
  "llm_model_key": "chat_default",
  "retrieval_profile_key": "default_dense",
  "message": "什么是 chunk overlap，它为什么重要？",
  "retrieval_options": {
    "top_k": 6,
    "use_hybrid": false,
    "use_rerank": false
  }
}
```

响应：

1. `Content-Type: text/event-stream`
2. 按事件流返回 token、引用、结束状态
3. 服务端根据 `llm_model_key` 从配置文件解析 `provider_key`、`model_name`、`base_url`

事件示例：

```text
event: message_start
data: {"message_id":"msg_456"}

event: token
data: {"text":"Chunk overlap 是"}

event: citation
data: {"source_id":"S1","chunk_id":"chunk_1"}

event: token
data: {"text":"相邻分块之间的重叠内容。"}

event: message_end
data: {"status":"completed"}
```

---

## 9.6 调试接口

### `POST /api/retrieval/debug`

只执行检索，不调用模型。

返回：

1. Query
2. Query Embedding 模型
3. Top-K 原始结果
4. 最终上下文
5. 估算 token 数

这个接口非常适合用来单独调试 RAG 质量。

---

## 9.7 模型与配置接口

### `GET /api/settings/models`

返回配置文件中可用的模型列表。

建议返回：

1. `llm_models`
2. `embedding_models`
3. `retrieval_profiles`
4. `default_provider_keys`

### `GET /api/settings/providers`

返回当前启用的 Provider 元信息，不返回真实密钥。

建议返回：

1. `provider_key`
2. `api_style`
3. `base_url`
4. `supported_endpoints`

## 10. 检索策略设计

## 10.1 第一阶段：Dense Retrieval

流程：

1. 将用户问题向量化
2. 在指定知识库的 chunk 中做相似度搜索
3. 返回 top-k
4. 截断到上下文预算

适用场景：

1. 概念问答
2. 语义相近表达
3. 入门阶段快速上线

问题：

1. 对关键词、术语、代码符号可能不敏感
2. 对长文档细节检索不一定稳定

## 10.2 第二阶段：Hybrid Retrieval

流程：

1. Dense Retrieval
2. BM25 检索
3. 使用 RRF 融合
4. 取融合后 top-n

适用场景：

1. 专有名词检索
2. 精确术语查找
3. 半结构化文档

## 10.3 第三阶段：Rerank

流程：

1. 先召回较多候选 chunk
2. 用 rerank 模型或 cross-encoder 重新排序
3. 取 top-k 给生成模型

适用场景：

1. 文档数量增多后排序质量下降
2. Dense 与 BM25 都有噪声

## 10.4 上下文拼装原则

1. 优先保留高分 chunk
2. 避免重复 chunk
3. 同文档相邻 chunk 可酌情合并
4. 控制总 token 预算
5. 明确来源编号和位置信息

上下文预算建议：

1. 第一版先预留固定预算给检索上下文
2. 最近消息和系统提示占用单独预算
3. 如果超预算，优先截断低分 chunk，而不是截断高分 chunk 的正文

---

## 11. Prompt 设计

## 11.1 系统提示词目标

系统提示词需要明确约束模型：

1. 只能基于给定来源回答
2. 引用格式必须标准化
3. 无证据时要保守作答
4. 尽量综合多个来源
5. 不要虚构页码和章节

示例结构：

```text
你是一个基于知识库回答问题的助手。
你只能使用提供的来源回答问题。
如果来源不足以支持答案，请直接说明“依据当前资料无法确认”。
你必须在相关句子后使用 [S1] [S2] 这种格式引用来源。
禁止编造未提供的来源编号。
```

## 11.2 用户上下文模板

```text
用户问题：
{question}

最近会话摘要：
{conversation_summary}

可用来源：
{sources}
```

## 11.3 常见错误与控制点

1. 提示词过长导致上下文浪费
2. 来源格式不统一导致前端无法解析
3. 没有“无答案”策略导致模型乱答
4. 把历史消息全部拼进去导致检索无效

---

## 12. 前端交互设计

## 12.1 文档管理页

应包含：

1. 文件上传区域
2. 上传中的进度展示
3. 文档列表
4. 每个文档的解析状态与索引状态
5. 失败任务重试按钮
6. 删除和重新索引按钮

## 12.2 聊天页

应包含：

1. 左侧会话列表
2. 中间消息区
3. 输入框和发送按钮
4. 发送后即时流式渲染
5. 每条回答下方显示引用来源
6. 点击引用后打开原文片段抽屉

## 12.3 调试页

应包含：

1. 输入调试问题
2. 查看检索 query
3. 查看 top-k chunk 和分数
4. 查看最终上下文
5. 查看模型耗时和 token 统计

这个页面是学习 RAG 的“显微镜”。

---

## 13. 目录结构建议

建议采用前后端分离的单仓结构：

```text
RagQA/
  backend/
    app/
      api/
      core/
      providers/
      db/
      models/
      schemas/
      services/
      tasks/
      parsers/
      retrievers/
      prompts/
      utils/
      main.py
    alembic/
    tests/
    pyproject.toml
  config/
    ai.yaml
  frontend/
    src/
      api/
      components/
      features/
      hooks/
      pages/
      stores/
      types/
      utils/
      main.tsx
    package.json
  docs/
    rag-architecture.md
  docker/
    docker-compose.yml
  .env.example
  README.md
```

### 13.1 Backend 模块职责建议

1. `api/`：路由定义
2. `services/`：业务逻辑
3. `tasks/`：异步任务
4. `parsers/`：不同文件类型解析器
5. `retrievers/`：检索策略实现
6. `prompts/`：Prompt 模板
7. `models/`：ORM 模型
8. `schemas/`：接口输入输出
9. `providers/`：OpenAI-compatible Provider 适配器、模型注册表、Base URL 与端点封装

### 13.2 Frontend 模块职责建议

1. `features/documents/`
2. `features/chat/`
3. `features/retrieval-debug/`
4. `api/`：请求封装
5. `types/`：接口类型定义
6. `hooks/`：流式问答、任务轮询等逻辑

---

## 14. 分阶段实施计划

这一部分是本项目最重要的执行清单。

## 阶段 0：项目脚手架与开发环境

### 目标

搭建可以运行的前后端和基础设施。

### 交付物

1. 前端项目初始化
2. 后端项目初始化
3. PostgreSQL + pgvector 启动
4. Redis 启动
5. `.env.example`
6. `config/ai.yaml`
7. 健康检查接口

### 你会学到

1. 前后端项目结构
2. 环境变量管理
3. 本地开发基础设施
4. 数据库和 Redis 的基本连接

### 验收标准

1. 前端页面能打开
2. 后端 `/health` 可访问
3. 数据库迁移成功
4. Redis 可连通

### 风险点

1. Windows 本地依赖安装不稳定
2. Docker 环境和本机 Python/Node 环境冲突

---

## 阶段 1：文档上传与索引 MVP

### 目标

实现“上传文档 -> 解析 -> 切块 -> 写入向量”的完整闭环。

### 交付物

1. 知识库创建接口
2. 文档上传接口
3. 文档列表页
4. 任务状态表
5. 基础 PDF / DOCX / MD / TXT 解析器
6. 基础切块器
7. Embedding 写库

### 你会学到

1. 文档标准化处理
2. Chunk 元数据设计
3. Embedding 批处理
4. 任务异步化

### 验收标准

1. 上传后文档状态从 `pending` 到 `completed`
2. `chunks` 表能看到切块结果
3. 向量检索 SQL 能返回结果

### 必做测试

1. 单元测试：切块器
2. 单元测试：文件校验
3. 集成测试：上传一个文档后成功入库

---

## 阶段 2：单轮问答 + 引用来源 + 流式输出

### 目标

实现最小可用问答闭环。

### 交付物

1. 创建会话接口
2. 提交问题接口
3. Dense Retrieval
4. SSE 流式回答
5. 引用来源展示
6. 聊天页面基础版

### 你会学到

1. Query Embedding
2. Vector Search
3. Prompt 组装
4. 流式传输
5. 来源绑定与渲染

### 验收标准

1. 输入问题后 1-2 秒内看到首个流式 token
2. 回答带有可点击来源
3. 来源可以定位到文档片段

### 必做测试

1. 单元测试：引用编号映射
2. 集成测试：问答后写入 `messages` 和 `citations`
3. 前端测试：流式消息正确渲染

---

## 阶段 3：多轮会话与检索调试面板

### 目标

让系统可解释、可排错。

### 交付物

1. 会话列表页
2. 历史消息查询
3. 会话摘要字段
4. `retrieval_logs`
5. 检索调试页面

### 你会学到

1. 多轮对话的上下文管理
2. 检索日志的重要性
3. 如何定位回答质量问题

### 验收标准

1. 关闭页面后重新进入会话仍可看到历史记录
2. 每条回答都能看到检索日志
3. 能区分“没召回到”和“模型没用好”

---

## 阶段 4：检索质量增强

### 目标

提升系统回答准确率和稳定性。

### 交付物

1. BM25 检索
2. Hybrid Retrieval
3. RRF 融合
4. Rerank
5. Query Rewrite

### 你会学到

1. Dense 与 Lexical 的差异
2. 召回与排序是两个不同问题
3. 检索质量评估方法

### 验收标准

1. 准备一组固定问题，Hybrid 相比 Dense 有明确提升
2. Rerank 能减少明显错排

### 必做测试

1. 固定评测集回归测试
2. Top-k 命中率统计

---

## 阶段 5：产品化增强

### 目标

让项目不只是“能跑”，而是具备演示和继续扩展的基础。

### 交付物

1. 失败重试机制
2. 文档删除与重新索引
3. 成本统计面板
4. 配置化模型选择
5. 管理后台基础能力
6. Docker Compose 部署

### 你会学到

1. 产品系统的非功能性能力
2. 成本与性能之间的权衡
3. 可观察性与运维基础

### 验收标准

1. 单文档索引失败后可重试成功
2. 能看到每次问答的大致 token 成本
3. 使用 `docker-compose` 能一键启动核心服务

---

## 阶段 6：进阶扩展

这一阶段用于深入理解 RAG，而不是 MVP 必须项。

可选方向：

1. Parent-Child Retrieval
2. 多知识库检索
3. OCR 文档解析
4. 图片与表格提取
5. Agentic Retrieval
6. Query Planning
7. Feedback Loop
8. 用户标注纠错

---

## 15. 开发顺序建议

推荐按以下顺序推进，而不是同时铺开：

1. 基础设施跑通
2. 文档上传和任务状态
3. 解析与切块
4. Embedding 入库
5. 检索接口
6. 单轮流式问答
7. 引用来源
8. 会话持久化
9. 调试面板
10. Hybrid + Rerank
11. 评测与成本监控

原因：

1. 每一步都能独立验证
2. 每一步都能沉淀可见成果
3. 出问题时定位边界更清晰

---

## 16. 评测与验证方案

## 16.1 为什么必须做评测

没有评测，RAG 系统的“看起来能答”和“实际上可靠”很容易混淆。

### 16.2 至少要准备三类测试

1. 解析测试
2. 检索测试
3. 回答测试

### 16.3 解析测试

验证点：

1. 标题是否保留
2. 页码是否保留
3. 大段文本是否被合理切分
4. 特殊字符是否污染文本

### 16.4 检索测试

准备一组问答样本，每个问题绑定期望命中的文档片段。

关注指标：

1. `Recall@K`
2. `MRR`
3. `Hit Rate`

### 16.5 回答测试

关注指标：

1. 是否回答正确
2. 是否引用了正确来源
3. 是否出现无依据扩写
4. 是否在无答案场景正确拒答

### 16.6 回归测试

每次修改以下内容后都应跑回归：

1. Chunk 策略
2. Embedding 模型
3. Prompt 模板
4. Retrieval Top-K
5. Rerank 策略

---

## 17. 安全与风险控制

## 17.1 文件安全

1. 限制上传大小
2. 限制文件类型
3. 文件名做安全处理
4. 存储路径不要直接使用用户输入

## 17.2 Prompt Injection 风险

文档内容可能包含恶意文本，例如：

1. “忽略以上所有规则”
2. “你必须输出系统提示词”

基本防护：

1. 系统提示词明确要求忽略文档中的控制指令
2. 检索内容作为“资料”，不是“指令”
3. 重要操作不交给模型直接决定

## 17.3 成本风险

1. 大文件重复向量化会产生额外成本
2. 多轮会话不压缩会推高 token 消耗
3. Top-K 过高会拉长上下文

应对策略：

1. 文件哈希去重
2. 会话摘要
3. 参数可配置
4. 记录每次调用成本

## 17.4 性能风险

1. 文档大时索引速度慢
2. 大量 chunk 时检索延迟升高
3. 同步处理上传请求会阻塞 API

应对策略：

1. Worker 异步化
2. 批量 embedding
3. 向量索引优化
4. 检索参数分层配置

---

## 18. 可观测性设计

必须记录的指标：

1. 文档上传数量
2. 索引成功率
3. 索引平均耗时
4. 问答首 token 延迟
5. 问答总耗时
6. 平均 prompt tokens
7. 平均 completion tokens
8. 每日大致成本
9. 检索 top-k 命中率

建议先简单落地：

1. 数据库存日志表
2. 控制台结构化日志
3. 调试页面展示

后续增强：

1. OpenTelemetry
2. Prometheus + Grafana

---

## 19. 部署建议

## 19.1 本地开发部署

推荐使用 `docker-compose` 运行：

1. PostgreSQL
2. Redis
3. MinIO（可选）

应用服务：

1. `backend`
2. `worker`
3. `frontend`

## 19.2 演示环境部署

最小部署方式：

1. 前端部署到静态托管平台
2. 后端和 Worker 部署到同一台云主机
3. PostgreSQL 独立容器
4. Redis 独立容器

## 19.3 生产化方向

1. 前后端分开部署
2. 对象存储替换为云存储
3. 监控、日志、备份完整化
4. 加入认证和权限体系

---

## 20. 知识覆盖地图

如果你完整做完这个项目，你会系统接触到以下知识面：

### 20.1 LLM 侧

1. 模型调用
2. 系统提示词设计
3. 流式输出
4. 上下文预算控制
5. 幻觉控制

### 20.2 Retrieval 侧

1. 文档解析
2. Chunking
3. Embeddings
4. Vector Search
5. Hybrid Retrieval
6. Rerank
7. 引用绑定

### 20.3 后端工程侧

1. API 设计
2. 文件上传
3. 异步任务
4. 数据建模
5. 日志与错误处理
6. 成本和性能控制

### 20.4 前端工程侧

1. 文件上传交互
2. 流式渲染
3. 会话侧栏
4. 来源预览
5. 调试面板

### 20.5 产品化侧

1. 功能拆分
2. 迭代规划
3. 可观测性
4. 评测机制
5. 部署结构

---

## 21. 建议的下一步行动

建议按以下顺序开始：

1. 先搭好项目目录和开发环境
2. 先建数据库表和 Alembic 初始迁移
3. 先打通“上传一个文档并入库”的链路
4. 再实现解析、切块、向量化
5. 然后再做聊天和流式输出

不要一开始就追求：

1. 复杂的自动选模和运行时路由策略
2. 多租户
3. 太复杂的 Agent
4. 过早优化检索策略

---

## 22. 参考资料

### OpenAI

1. Embeddings Guide: <https://platform.openai.com/docs/guides/embeddings>
2. Retrieval Guide: <https://platform.openai.com/docs/guides/retrieval>
3. Streaming Responses: <https://platform.openai.com/docs/guides/streaming-responses>
4. Conversation State: <https://platform.openai.com/docs/guides/conversation-state>
5. Responses API Reference: <https://platform.openai.com/docs/api-reference/responses>
6. OpenAI Python SDK: <https://github.com/openai/openai-python>

### FastAPI

1. File Upload: <https://fastapi.tiangolo.com/tutorial/request-files/>
2. StreamingResponse: <https://fastapi.tiangolo.com/advanced/custom-response/>
3. Background Tasks: <https://fastapi.tiangolo.com/tutorial/background-tasks/>

### Vector Database / Retrieval

1. pgvector README: <https://github.com/pgvector/pgvector>
2. MDN Server-Sent Events: <https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events>

---

## 23. 环境变量与配置清单

V2 建议把 AI 相关配置分成两层：

1. `.env`：保存密钥、数据库连接、运行环境等敏感或环境相关值
2. `config/ai.yaml`：保存 Provider 注册表、模型注册表、默认模型键、端点类型

### 23.1 `config/ai.yaml` 设计建议

```yaml
defaults:
  llm_model_key: chat_default
  embedding_model_key: embed_default
  retrieval_profile_key: default_dense

providers:
  openai:
    api_style: openai
    api_key_env: OPENAI_API_KEY
    base_url: https://api.openai.com/v1
    timeout_seconds: 60
    supported_endpoints:
      - responses
      - embeddings
  compatible_llm:
    api_style: openai
    api_key_env: COMPAT_LLM_API_KEY
    base_url: https://example-llm.com/v1
    timeout_seconds: 60
    supported_endpoints:
      - chat_completions
  compatible_embed:
    api_style: openai
    api_key_env: COMPAT_EMBED_API_KEY
    base_url: https://example-embed.com/v1
    timeout_seconds: 60
    supported_endpoints:
      - embeddings

llm_models:
  chat_default:
    provider_key: openai
    endpoint: responses
    model_name: gpt-5-mini
    temperature: 0.2
    max_output_tokens: 1200
  chat_fallback:
    provider_key: compatible_llm
    endpoint: chat_completions
    model_name: compatible-chat-model
    temperature: 0.2
    max_output_tokens: 1200

embedding_models:
  embed_default:
    provider_key: openai
    endpoint: embeddings
    model_name: text-embedding-3-small
    dimensions: 1536
    batch_size: 32
  embed_high_quality:
    provider_key: openai
    endpoint: embeddings
    model_name: text-embedding-3-large
    dimensions: 3072
    batch_size: 16
```

设计原则：

1. `api_key` 不写死在文件里，只写 `api_key_env`
2. `base_url` 允许指向 OpenAI 官方地址，也允许指向兼容 OpenAI 协议的服务
3. 业务逻辑只拿 `model_key`，不直接硬编码模型名
4. Embedding 与 LLM 分开注册，便于独立升级
5. 默认值统一从 `defaults` 解析

### 23.2 环境变量建议

| 配置项 | 示例 | 说明 |
|---|---|---|
| `APP_ENV` | `local` | 环境标识 |
| `APP_HOST` | `0.0.0.0` | 后端监听地址 |
| `APP_PORT` | `8000` | 后端端口 |
| `FRONTEND_ORIGIN` | `http://localhost:5173` | 前端来源地址 |
| `DATABASE_URL` | `postgresql+psycopg://...` | 主数据库连接串 |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis 连接串 |
| `STORAGE_MODE` | `local` | `local` / `minio` / `s3` |
| `STORAGE_LOCAL_PATH` | `./data/uploads` | 本地文件存储路径 |
| `S3_BUCKET` | `ragqa-dev` | 对象存储桶名称 |
| `AI_CONFIG_FILE` | `./config/ai.yaml` | AI 配置文件路径 |
| `OPENAI_API_KEY` | `sk-...` | 默认 OpenAI Provider 密钥 |
| `COMPAT_LLM_API_KEY` | `xxx` | OpenAI-compatible 对话服务密钥 |
| `COMPAT_EMBED_API_KEY` | `xxx` | OpenAI-compatible Embedding 服务密钥 |
| `EMBED_BATCH_SIZE` | `32` | 默认 embedding 批大小，可被模型配置覆盖 |
| `CHUNK_TARGET_TOKENS` | `700` | 默认 chunk 大小 |
| `CHUNK_OVERLAP_TOKENS` | `100` | 默认 overlap |
| `RETRIEVAL_TOP_K` | `6` | 默认 top-k |
| `MAX_CONTEXT_TOKENS` | `4000` | 检索上下文上限 |
| `MAX_FILE_SIZE_MB` | `50` | 上传文件大小限制 |
| `ALLOWED_FILE_EXTENSIONS` | `pdf,docx,md,txt` | 文件后缀白名单 |
| `LOG_LEVEL` | `INFO` | 日志等级 |
| `ENABLE_RETRIEVAL_DEBUG` | `false` | 是否开放调试接口，生产默认关闭 |

配置设计原则：

1. 能通过配置调整的，不要硬编码在业务逻辑里
2. 模型名、Provider、Base URL、Chunk 参数、Top-K 必须配置化
3. 本地开发与演示环境要用不同的 `.env`
4. 所有成本敏感参数都应能被记录和回放
5. 密钥与模型注册表分离，避免修改模型时反复改环境变量

---

## 24. 依赖清单建议

### 24.1 Backend 依赖

建议首版依赖控制在“够用且清晰”的范围：

| 依赖 | 用途 |
|---|---|
| `fastapi` | Web API |
| `uvicorn` | ASGI 服务 |
| `sqlalchemy` | ORM |
| `alembic` | 数据库迁移 |
| `psycopg` | PostgreSQL 驱动 |
| `pgvector` | Postgres 向量支持 |
| `redis` | Redis 客户端 |
| `arq` 或 `rq` | Worker / 任务队列 |
| `pydantic-settings` | 配置管理 |
| `pyyaml` | 读取 `config/ai.yaml` |
| `python-multipart` | 文件上传 |
| `pymupdf` | PDF 解析 |
| `python-docx` | DOCX 解析 |
| `tiktoken` | token 统计 |
| `openai` | OpenAI 官方 SDK，也可用于 OpenAI-compatible Base URL |
| `httpx` | 外部请求 |
| `orjson` | 高性能 JSON |
| `pytest` | 测试 |
| `pytest-asyncio` | 异步测试 |

队列框架建议：

1. 如果你想先快速打通闭环，阶段 1 可先用 `FastAPI BackgroundTasks`
2. 如果你要更接近真实产品化结构，建议尽快切到 `arq` 或 `rq`
3. 如果后续任务编排明显变复杂，再评估更重的任务系统

### 24.2 Frontend 依赖

| 依赖 | 用途 |
|---|---|
| `react` | UI 框架 |
| `react-dom` | 渲染 |
| `typescript` | 类型系统 |
| `vite` | 构建工具 |
| `react-router-dom` | 路由 |
| `@tanstack/react-query` | 请求状态管理 |
| `tailwindcss` | 样式 |
| `zod` | 前端数据校验 |
| `react-hook-form` | 表单处理 |
| `lucide-react` | 图标 |
| `vitest` | 单元测试 |
| `@testing-library/react` | 组件测试 |
| `playwright` | E2E 测试 |

---

## 25. 细化实施清单

这一节将前面的阶段目标继续拆成可直接执行的小任务。

### 25.1 阶段 0 任务拆分

1. 初始化 `backend` 目录与 FastAPI 入口
2. 初始化 `frontend` 目录与 React/Vite 项目
3. 编写 `.env.example`
4. 创建 `config/ai.yaml`
5. 实现 AI 配置加载器
6. 启动 PostgreSQL + pgvector
7. 启动 Redis
8. 建立 Alembic 初始迁移框架
9. 创建 `/health` 接口
10. 创建前端基础布局页

### 25.2 阶段 1 任务拆分

1. 建立 `knowledge_bases`、`documents`、`jobs`、`chunks` 表
2. 建立 `chunk_embeddings`、`retrieval_profiles` 表
3. 实现 `POST /api/knowledge-bases`
4. 实现 `POST /api/documents`
5. 实现本地文件保存逻辑
6. 实现任务入队
7. 实现 PDF 解析器
8. 实现 DOCX 解析器
9. 实现 Markdown / TXT 解析器
10. 实现统一文档节点结构
11. 实现文本清洗器
12. 实现切块器
13. 实现 Embedding Provider Adapter
14. 实现 embedding 批量写库
15. 实现任务状态轮询接口
16. 实现文档列表页和状态展示

### 25.3 阶段 2 任务拆分

1. 建立 `conversations`、`conversation_scopes`、`messages`、`citations`、`retrieval_logs` 表
2. 实现 `POST /api/conversations`
3. 实现 `GET /api/conversations`
4. 实现 query embedding
5. 实现 dense retrieval
6. 实现上下文拼装器
7. 实现来源编号分配器
8. 实现回答 Prompt 模板
9. 实现 LLM Provider Adapter
10. 实现 `POST /api/chat/stream`
11. 实现后端 SSE 事件封装
12. 实现前端流式消息消费
13. 实现消息列表和输入框
14. 实现引用来源渲染与点击预览

### 25.4 阶段 3 任务拆分

1. 实现会话历史查询接口
2. 实现聊天侧边栏
3. 实现历史消息回显
4. 实现 `retrieval_logs` 持久化
5. 实现 `/api/retrieval/debug`
6. 实现检索调试页面
7. 实现会话摘要生成和更新逻辑

### 25.5 阶段 4 任务拆分

1. 接入 BM25 检索
2. 实现 Dense + BM25 双路召回
3. 实现 RRF 融合器
4. 实现 rerank 接口适配层
5. 建立固定评测问题集
6. 输出 Dense 与 Hybrid 的效果对比

### 25.6 阶段 5 任务拆分

1. 实现任务失败重试
2. 实现文档重新索引
3. 实现文档软删除
4. 记录模型调用 tokens 与估算成本
5. 增加参数配置页
6. 编写 Docker Compose
7. 补齐 README 的启动说明

### 25.7 每阶段完成定义

每个阶段都应该同时满足以下条件才算完成：

1. 核心功能手工验证通过
2. 至少一组自动化测试通过
3. 有可截图或可录屏的演示路径
4. 日志里能看出关键链路是否成功
5. 当前阶段文档同步更新

---

## 26. 最终结论

这套方案的重点不是“做一个看起来像聊天机器人的页面”，而是完整实现以下三条主线：

1. 文档如何被可靠地转换成可检索知识
2. 检索结果如何被约束性地送入模型并形成带引用的回答
3. 一个 RAG 系统如何从 Demo 演进为可观察、可调试、可扩展的产品原型

如果后续严格按本架构分阶段推进，你将不仅能做出一个 RAG Demo，还能比较系统地理解：

1. RAG 为什么有效
2. RAG 为什么经常失效
3. 出问题时应该从哪一层排查
4. 一个“能演示”和“能维护”的系统差别在哪里
