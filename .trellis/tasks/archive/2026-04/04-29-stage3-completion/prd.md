# 阶段3完善：会话管理、摘要生成与 embedding 可视化

## 目标
补齐阶段3剩余的 3 项未完成功能，使多轮会话与检索调试功能闭环。

## 需求

### 1. 会话侧边栏完善（重命名、删除会话）

#### 后端
- `PATCH /api/conversations/{id}` — 更新会话标题
  - 请求体：`{ "title": "新标题" }`
  - 返回更新后的 `ConversationRead`
- `DELETE /api/conversations/{id}` — 删除会话（级联删除 messages、citations、retrieval_logs、scopes）
- `ConversationService` 新增方法：
  - `update_conversation(session, conversation_id, title)` — 更新标题
  - `delete_conversation(session, conversation_id)` — 删除会话

#### Schema
- `ConversationUpdate`：含 `title: str`

#### 前端
- `conversationApi.update(id, title)` 和 `conversationApi.delete(id)` 封装
- 会话卡片增加下拉菜单：重命名、删除
- 重命名：内联编辑模式（点击后变为 input）
- 删除：确认弹窗后调用 DELETE，刷新列表

### 2. 会话标题自动生成（LLM）

#### 后端
- `Conversation` model 复用已有 `title` 字段（nullable，初始为 None）
- 首次对话完成后，异步调用 LLM 生成标题
  - 用第一条用户消息的前 50 字 + 助手回复的前 100 字作为输入
  - 若 LLM 不可用，fallback 取用户消息前 20 字作为标题
- 新增 `ConversationService.auto_title(session, conversation_id, user_msg, assistant_msg)` 方法

#### 前端
- 创建新会话后，标题显示 "新会话"
- SSE `message_end` 事件增加可选 `conversation_title` 字段
- 收到 `conversation_title` 后更新侧边栏对应会话标题

### 3. 检索调试：embedding 向量可视化

#### 后端
- `ChunkDebugInfo` 增加可选字段 `embedding: list[float] | None`
  - 返回完整 embedding 向量
  - 受 `include_embeddings` 请求参数控制（默认 false）
- `RetrievalDebugRequest` 增加 `include_embeddings: bool = False`
- `RetrievalDebugResponse` 增加 `query_embedding: list[float] | None`（完整向量）

#### 前端
- 检索请求增加 `include_embeddings` 开关
- 开启后，每个 chunk 下方显示 embedding 向量的可视化条形图
- query embedding 也显示完整向量条形图，便于直观对比

## 验收标准
- [ ] `PATCH /api/conversations/{id}` 可重命名会话
- [ ] `DELETE /api/conversations/{id}` 删除会话及所有关联数据
- [ ] 会话列表支持内联重命名和删除（带确认弹窗）
- [ ] 首次对话后自动生成会话标题，侧边栏实时更新
- [ ] 检索调试页面可查看 embedding 向量可视化
- [ ] lint / type-check 通过

## Definition of Done
- 后端测试覆盖新增接口
- 前端类型检查无报错
- 遵循已有的分层架构（route → service → model）和依赖注入模式

## Decision (ADR-lite)

**会话标题生成策略**: LLM 自动生成。首次问答后异步调用 LLM 生成简短标题，LLM 不可用时 fallback 取用户消息前 20 字。

**Embedding 可视化深度**: 全量返回。用户勾选 `include_embeddings` 后返回完整向量数据，前端用条形图展示所有维度。
- 会话分页（后续优化）
- 完整 embedding 向量可视化（用户选择），包含前 10 维预览和全量切换
- t-SNE / UMAP 降维可视化（复杂度高，后续阶段考虑）
- LLM 标题生成的 prompt 调优（使用简单 prompt 即可）

## Out of Scope

- 会话分页（后续优化）
- t-SNE / UMAP 降维可视化（复杂度高，后续阶段考虑）
- LLM 标题生成的 prompt 调优（使用简单 prompt 即可）

## Technical Notes

### 现有模式
- 路由层：`APIRouter` + `Depends` 注入 service（参考 `documents.py`、`conversations.py`）
- Service 层：`@lru_cache` 单例 factory（参考 `get_conversation_service`、`get_document_ingestion_service`）
- 前端 API 封装：`fetch` + `handleResponse`，TanStack Query 管理状态
- SSE 事件格式：`event: <type>\ndata: <json>\n\n`

### 关键文件
- `backend/app/models/stage2.py` — Conversation model（已有 title 字段，nullable）
- `backend/app/services/conversations.py` — ConversationService
- `backend/app/services/chat.py` — stream_chat（需要在这里加入 auto_title）
- `backend/app/api/routes/conversations.py` — 路由
- `backend/app/schemas/conversation.py` — Schema
- `backend/app/schemas/retrieval.py` — RetrievalDebugRequest/Response
- `backend/app/services/retrieval.py` — DenseRetrievalService.debug_retrieve
- `frontend/src/pages/Chat/index.tsx` — 聊天页面
- `frontend/src/pages/RetrievalDebug/index.tsx` — 检索调试页面
- `frontend/src/api/index.ts` — API 封装
- `frontend/src/types/index.ts` — TypeScript 类型