# 阶段3：检索调试接口与调试页面

## 目标
实现检索调试能力，让开发者和用户可以独立验证检索质量，不依赖模型生成。

## 需求

### 后端

1. `POST /api/retrieval/debug`
   - 请求体：`{ "knowledge_base_id": "uuid", "query": "问题文本", "top_k": 6 }`
   - 不调用 LLM，只执行 Dense Retrieval
   - 返回：query embedding 模型、检索到的 top-k chunks（含相似度分数）、检索到的上下文片段
   - 接口受 `ENABLE_RETRIEVAL_DEBUG` 配置控制，生产环境可关闭

2. `GET /api/conversations/{id}/retrieval-logs`
   - 返回该会话下所有 retrieval_logs 记录
   - 按 created_at 降序排列

### Schema

3. `RetrievalDebugRequest`：含 `knowledge_base_id`, `query`, `top_k`
4. `RetrievalDebugResponse`：含 `query`, `embedding_model`, `query_embedding`, `chunks` 列表
5. `RetrievalLogRead`：含 `id`, `conversation_id`, `user_message_id`, `query_text`, `results`, `context_snapshot`, `created_at`

### 前端

6. `retrievalApi.debug(payload)` 和 `conversationApi.getRetrievalLogs(id)` 封装
7. 新增检索调试页面 `/debug/retrieval`
   - 输入框输入问题
   - 选择知识库
   - 点击「仅检索」按钮
   - 展示：query embedding 信息、top-k chunks 列表（含分数）、拼装后的上下文预览

## 验收标准
- [x] `POST /api/retrieval/debug` 返回正确的检索调试信息
- [x] `GET /api/conversations/{id}/retrieval-logs` 返回会话的检索日志
- [x] 接口受 `ENABLE_RETRIEVAL_DEBUG` 控制
- [x] 前端调试页面可独立验证检索质量
- [x] lint / type-check 通过
