# 完善阶段2：历史消息查询与前端回显

## 目标
实现 `GET /api/conversations/{id}/messages` 接口，使前端 Chat 页面支持历史消息回显（切换会话后加载历史记录）。

## 需求

### 后端

1. `ConversationService.get_conversation(session, conversation_id)` — 按 ID 查询单条会话（含 scopes）
2. `ConversationService.get_conversation_messages(session, conversation_id)` — 查询会话的历史消息，按 `created_at` 升序排列，同时预加载关联的 `citations`
3. `GET /api/conversations/{id}/messages` — 返回消息列表；若会话不存在返回 404

### Schema

4. `MessageRead`：含 `id`, `conversation_id`, `role`, `status`, `content`, `created_at`, `updated_at`, `citations`
5. `CitationRead`：含 `id`, `source_id`, `source_label`, `snippet`, `chunk_id`

### 前端

6. `conversationApi.getMessages(id)` API 封装
7. 扩展全局 `Message` 类型：增加可选 `citations?: Citation[]`
8. Chat 页面：点击已有会话时自动加载历史消息并映射为 `UiMessage` 渲染

## 验收标准
- [x] `GET /api/conversations/{id}/messages` 返回 200，消息按时间升序
- [x] 消息不存在时返回 404
- [x] 每条消息包含其关联的 citations
- [x] 前端切换会话时自动加载并渲染历史消息
- [x] lint / type-check 通关
