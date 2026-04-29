# Stage 1 索引流程说明

本文档解释 RagQA 在 Stage 1 中，文档从上传成功到完成索引的整体流程，重点说明以下几个环节：

- 文档解析
- 文本清洗
- 文本切块
- embedding 生成
- 数据落库

对应核心实现文件：

- `backend/app/services/documents.py`
- `backend/app/services/indexing.py`
- `backend/app/providers/embedding.py`

## 1. 整体目标

Stage 1 的目标不是“把文件存起来”，而是把原始文档转换成后续可检索的数据结构。

最终需要得到两类核心数据：

1. `chunks`
   用来保存切分后的文本片段及其元数据。
2. `chunk_embeddings`
   用来保存每个文本片段对应的向量表示。

这样在后续问答阶段，系统才能把用户问题转换成 query embedding，再和这些 chunk 的 embedding 做相似度匹配。

## 2. 从上传到后台索引的调用链

整体调用链如下：

1. 用户调用 `POST /api/documents`
2. 路由进入 `upload_document()`
3. 路由调用 `DocumentIngestionService.create_upload()`
4. `create_upload()` 完成文件校验、本地保存、创建 `document` 和 `job`
5. `create_upload()` 通过 `BackgroundTasks` 注册 `indexing_service.process_job(job.id)`
6. HTTP 接口先返回 `202 Accepted`
7. 响应返回后，FastAPI 在后台执行 `process_job(job.id)`
8. `process_job()` 完成解析、清洗、切块、embedding、写库

这意味着：

- 上传接口本身不阻塞等待解析完成
- 前端可以先拿到 `job_id`
- 再通过轮询任务状态查看索引是否完成

这种设计适合 Stage 1，因为实现简单，且已经能打通完整闭环。

## 3. 主流程分解

`IndexingService.process_job()` 是整个 Stage 1 索引的入口。

它的大致步骤是：

1. 查询 `job` 和 `document`
2. 把任务状态更新为 `running`
3. 解析文档，得到 `DocumentNode`
4. 清洗文本
5. 切块，得到 `ChunkDraft`
6. 写入 `chunks`
7. 生成 embedding
8. 写入 `chunk_embeddings`
9. 更新任务状态为 `completed`

如果过程中任一步报错：

- `job.status` 会被标记为 `failed`
- `document.parse_status` 和 `document.index_status` 也会标记为 `failed`
- 错误信息会写入 `error_message`

## 4. 第一步：文档解析

### 4.1 解析做了什么

系统会根据文件扩展名，把文档分发给不同解析器：

- `txt` -> `_parse_plain_text()`
- `md` -> `_parse_markdown()`
- `docx` -> `_parse_docx()`
- `pdf` -> `_parse_pdf()`

这些解析器最终都会返回统一的数据结构：`DocumentNode`。

`DocumentNode` 可以理解为“标准化后的文档节点”，主要包含：

- `text`：文本内容
- `page_no`：页码
- `section_path`：章节路径
- `block_type`：块类型
- `char_start` / `char_end`：字符区间

### 4.2 为什么要先统一成 `DocumentNode`

因为不同文件格式差异很大：

- TXT 基本只有纯文本
- Markdown 有标题层级
- DOCX 有段落和 Heading 样式
- PDF 常常只能按页和文本块提取内容

如果不先统一成一个中间结构，后面的清洗、切块、写库逻辑就要对每种格式分别处理，复杂度会快速上升。

所以这里采用的是：

- 前端格式解析阶段允许分叉
- 一旦进入后续流水线，全部用统一结构处理

这是一种很典型的“先做标准化，再做通用处理”的设计。

## 5. 第二步：文本清洗

### 5.1 清洗做了什么

解析完成后，会进入 `_clean_nodes()` 和 `_clean_text()`。

主要处理包括：

- 统一换行符
- 压缩多余空格和 tab
- 去掉无意义空行
- 保留有意义的换行
- 重新计算清洗后文本的字符位置

### 5.2 为什么需要清洗

原始解析结果通常不适合直接切块：

- PDF 提取出来的文本常带有奇怪空格和换行
- DOCX 可能有很多空段落
- Markdown 解析后可能残留格式噪声

如果不清洗，会出现这些问题：

1. 切块边界不稳定
2. token 估算失真
3. embedding 语义质量下降
4. 后续展示给用户的文本片段可读性差

所以清洗的目的不是“美化文本”，而是让后续的切块和检索更稳定。

## 6. 第三步：文本切块

### 6.1 切块做了什么

清洗后的 `DocumentNode` 会进入 `_build_chunks()`。

每个 node 的文本会进一步调用 `_split_text()` 拆分成多个 chunk。

生成的中间结果是 `ChunkDraft`，它包含：

- `content`：chunk 正文
- `token_count`：估算 token 数
- `source_label`：来源标签
- `page_no`
- `section_path`
- `content_preview`
- `content_hash`

### 6.2 为什么不能整篇文档直接做 embedding

因为整篇文档通常太长，而且语义过于发散。

直接对整篇文档生成一个 embedding，会带来几个问题：

1. 向量表达过于混合，不够聚焦
2. 查询命中时只能命中整篇，而不是具体片段
3. 成本高，且后续引用粒度太粗

检索系统更适合处理“长度适中、语义相对集中”的文本单元，所以需要切块。

### 6.3 当前切块策略

当前 `_split_text()` 的思路是：

1. 先估算当前文本 token 数
2. 如果未超过目标阈值，直接返回一个 chunk
3. 如果太长，优先按自然边界切分
   - 句号
   - 问号
   - 感叹号
   - 换行
4. 如果单个 segment 仍然太长，再进入 `_split_long_segment()` 做兜底切分
5. 在相邻 chunk 之间保留 overlap

### 6.4 为什么优先按自然边界切

因为语义通常是按句子、段落组织的。

如果纯按字符长度硬切，很容易把一段语义完整的话拆开，导致：

- 上下文断裂
- embedding 表达不完整
- 检索命中的片段难以直接展示给用户

所以当前设计尽量先保留自然语义边界，再满足长度约束。

### 6.5 为什么需要 overlap

chunk 边界附近最容易发生语义丢失。

例如：

- chunk A 结尾是“本制度适用于”
- chunk B 开头是“所有正式员工”

如果两者完全不重叠，那么任何一个 chunk 单独拿出来都不完整。

overlap 的作用就是：

- 让相邻 chunk 共享一小部分上下文
- 减少边界切断带来的信息损失
- 提高检索命中后的可理解性

这不是为了“重复存储”，而是为了降低语义断裂的风险。

## 7. 第四步：写入 `chunks`

切块完成后，会调用 `_replace_document_chunks()` 把 chunk 写入数据库。

这个方法不是简单追加，而是：

1. 找出当前文档已有的旧 chunks
2. 先删除旧 `ChunkEmbedding`
3. 再删除旧 `Chunk`
4. 最后写入新 chunks

### 为什么要先删旧数据再写新数据

因为同一个文档重新索引时，切块结果可能已经变化：

- 清洗规则变了
- chunk 参数变了
- 解析器输出变了

如果旧数据不清掉，会出现：

- 一份文档有多套 chunk
- embedding 和 chunk 不对应
- 检索结果混乱

所以当前策略是“对单文档全量替换”，这能保证索引状态一致。

## 8. 第五步：生成 embedding

### 8.1 embedding 做了什么

写入 chunks 后，系统会对每个 chunk 的 `content` 调用 `EmbeddingService.embed_texts()`。

它会根据配置决定使用哪个 embedding model。

如果配置了可用的 API key，就走远程 provider。
如果没有可用 API key，就走本地 fallback 逻辑，用 hash 生成一个伪向量。

### 8.2 为什么 embedding 必须在切块之后做

因为 embedding 的输入应该是最终可检索单元，也就是 chunk。

如果在切块前做 embedding，会出现两个问题：

1. 向量和最终检索片段对不上
2. 后续无法准确把命中的向量映射回具体文本片段

所以顺序必须是：

- 先清洗
- 再切块
- 再对 chunk 做 embedding

### 8.3 为什么要有 fallback embedding

Stage 1 的重点是把流程打通，而不是一开始就强依赖外部服务。

有 fallback 的好处是：

- 本地测试时不依赖真实 API
- CI 和开发环境更稳定
- 可以先验证“上传 -> 解析 -> 切块 -> 写库”的流程是否完整

这是一种典型的工程取舍：先保证闭环，再逐步替换成真实能力。

## 9. 第六步：写入 `chunk_embeddings`

embedding 生成完成后，会调用 `_replace_embeddings()`。

它会：

1. 按 `chunk_index` 顺序重新查询当前文档的 chunks
2. 检查 chunk 数量和 embedding 数量是否一致
3. 删除旧 embeddings
4. 为每个 chunk 写入一条新的 `ChunkEmbedding`

同时还会记录一些模型信息，例如：

- `provider_key`
- `model_key`
- `model_name`
- `vector_dim`
- `embedding_version`

### 为什么这些元数据也要一起存

因为向量不是脱离模型独立存在的。

不同模型生成的 embedding：

- 维度可能不同
- 分布可能不同
- 不能直接混用

把模型信息一起保存，有几个好处：

1. 方便排查检索问题
2. 方便后续做版本切换
3. 方便实现重建索引
4. 避免不同来源的向量混淆

## 10. 为什么整个流程要分成这么多步

可以把这条链路理解成三次转换：

1. 原始文件 -> 标准化文本节点 `DocumentNode`
2. 文本节点 -> 可检索片段 `ChunkDraft` / `Chunk`
3. 可检索片段 -> 向量 `ChunkEmbedding`

每一步解决的是不同问题：

- 解析：解决“不同格式怎么读”
- 清洗：解决“原始文本太脏”
- 切块：解决“文档太长、语义不聚焦”
- embedding：解决“如何做语义相似度检索”

如果把这些步骤混在一起，代码会难维护，也很难定位问题。

当前这种分层方式的优点是：

- 每一步职责清晰
- 易于测试
- 易于替换单个环节
- 方便后续扩展更多格式和更复杂检索能力

## 11. 当前 Stage 1 设计的工程特点

### 优点

- 流程闭环完整
- 支持多种文档格式
- 已经有清晰的中间结构
- 支持后台异步处理
- 支持本地 fallback embedding，方便测试

### 当前边界

这套设计目前更偏向 MVP：

- 使用 `BackgroundTasks`，而不是独立 Worker 队列
- embedding 存在 JSON 字段里，而不是真正的 pgvector 检索实现
- 切块策略是基础版，后续还可以继续优化

这意味着它很适合 Stage 1 学习和打通闭环，但后续进入生产化时，仍有继续演进空间。

## 12. 一句话总结

Stage 1 的索引流程，本质上是在做一件事：

把“不规则、不可直接检索的原始文档”，逐步转换成“结构化文本片段 + 可计算相似度的向量”，为后续问答检索提供基础数据。
