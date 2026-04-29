# 完善阶段1：文档删除、重新索引、知识库详情页

## 目标
补齐阶段1（文档上传与索引 MVP）剩余的3个未完成项。

## 需求

### 后端

1. `DELETE /api/documents/{id}`
   - 根据 `document_id` 查找文档记录
   - 若文件存在本地磁盘，则删除物理文件
   - 级联删除数据库中的文档记录（`chunks`、`chunk_embeddings` 通过外键 `ondelete="CASCADE"` 自动清理）
   - 若文档不存在返回 400

2. `POST /api/documents/{id}/reindex`
   - 根据 `document_id` 查找文档
   - 验证原始文件是否仍存在
   - 将 `parse_status` 和 `index_status` 重置为 `pending`
   - 创建新的 `Job`（类型 `reindex`）
   - 通过 `BackgroundTasks` 调度 `indexing_service.process_job`
   - 返回 `202 Accepted` 及新 `job_id`

### 前端

3. 知识库详情页功能补全
   - 文档列表展示（已有）
   - 文件上传（已有）
   - 文档删除按钮（调用 `DELETE` 接口）
   - 重新索引按钮（调用 `POST /reindex` 接口）
   - 索引状态实时轮询（已有，3秒间隔）

## 验收标准
- [x] 删除文档后数据库记录和物理文件均被清理
- [x] 重新索引后文档状态回到 pending 并生成新的 job
- [x] 前端详情页可正常删除和重新索引文档
- [x] lint / type-check 通过

## 技术决策
- 无需额外表结构变更，复用现有 `documents`、`jobs`、`chunks`、`chunk_embeddings` 及外键级联
- 前端复用已有的 `useMutation` + `useQuery` TanStack Query 模式
