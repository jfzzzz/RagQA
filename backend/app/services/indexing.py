from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.settings import Settings, get_settings
from app.db.session import get_session_factory
from app.models import (
    Chunk,
    ChunkEmbedding,
    Document,
    IndexStatus,
    Job,
    JobStatus,
    ParseStatus,
)
from app.providers.embedding import EmbeddingService, get_embedding_service

try:  # Optional dependencies installed in Stage 1.
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover
    fitz = None

try:
    from docx import Document as DocxDocument
except ImportError:  # pragma: no cover
    DocxDocument = None

try:
    import tiktoken
except ImportError:  # pragma: no cover
    tiktoken = None


@dataclass(slots=True)
class DocumentNode:
    """由不同格式解析器产出的标准化解析单元。

    每个 node 表示源文档里的一个可读文本块，此时还没有进入
    chunking 和 embedding 阶段。
    """

    node_id: str
    page_no: int | None
    section_path: list[str]
    text: str
    block_type: str
    char_start: int = 0
    char_end: int = 0


@dataclass(slots=True)
class ChunkDraft:
    """准备写入数据库的内存态 chunk 数据。"""

    page_no: int | None
    section_path: list[str]
    char_start: int
    char_end: int
    token_count: int
    content: str
    content_preview: str
    source_label: str
    content_hash: str
    block_type: str


class IndexingService:
    """负责 Stage 1 从解析到 embedding 存储的整条索引流水线。"""

    def __init__(
        self,
        session_factory: sessionmaker,
        settings: Settings,
        embedding_service: EmbeddingService,
    ) -> None:
        self.session_factory = session_factory
        self.settings = settings
        self.embedding_service = embedding_service

    def process_job(self, job_id: UUID) -> None:
        """执行单个文档索引任务的完整流程。

        这个方法会在上传成功后，由 `BackgroundTasks` 调度执行。
        """

        with self.session_factory() as session:
            job = session.get(Job, job_id)
            if job is None:
                return

            document = session.get(Document, job.target_id)
            if document is None:
                self._mark_job_failed(session, job, None, "Document not found for indexing job.")
                return

            try:
                # 第 1 步：先把 job 和 document 更新为运行中状态。
                self._mark_job_running(session, job, document)

                # 第 2 步：把原始文件解析成标准化 nodes。
                nodes = self._parse_document(document)
                self._update_progress(session, job, 30)

                # 第 3 步：清洗文本，并切成可用于检索的 chunks。
                cleaned_nodes = self._clean_nodes(nodes)
                chunks = self._build_chunks(document.filename, cleaned_nodes)
                if not chunks:
                    raise ValueError("No chunks were generated from the uploaded document.")
                self._update_progress(session, job, 60)

                # 第 4 步：替换这个文档当前已有的 chunks。
                self._replace_document_chunks(session, document, chunks)
                self._update_progress(session, job, 80)

                # 第 5 步：生成 embeddings 并写入数据库。
                resolved_model, vectors = self.embedding_service.embed_texts([chunk.content for chunk in chunks])
                self._replace_embeddings(session, document, resolved_model, vectors)

                document.parse_status = ParseStatus.COMPLETED.value
                document.index_status = IndexStatus.COMPLETED.value
                document.error_message = None

                job.status = JobStatus.COMPLETED.value
                job.progress = 100
                job.error_message = None
                job.finished_at = datetime.now(timezone.utc)
                session.commit()
            except Exception as exc:
                session.rollback()
                self._mark_job_failed(session, job, document, str(exc))

    def _mark_job_running(self, session: Session, job: Job, document: Document) -> None:
        """在真正开始重任务前，把 pending 状态持久化为 running。"""

        now = datetime.now(timezone.utc)
        job.status = JobStatus.RUNNING.value
        job.progress = 5
        job.attempts += 1
        job.started_at = now
        job.error_message = None

        document.parse_status = ParseStatus.PROCESSING.value
        document.index_status = IndexStatus.PROCESSING.value
        document.error_message = None
        session.commit()

    def _update_progress(self, session: Session, job: Job, progress: int) -> None:
        """保存粗粒度进度，供 frontend 轮询任务状态。"""

        job.progress = progress
        session.commit()

    def _mark_job_failed(self, session: Session, job: Job, document: Document | None, message: str) -> None:
        """把 job 及其对应 document 的失败终态持久化下来。"""

        now = datetime.now(timezone.utc)
        job.status = JobStatus.FAILED.value
        job.progress = 100
        job.error_message = message
        job.finished_at = now

        if document is not None:
            document.parse_status = ParseStatus.FAILED.value
            document.index_status = IndexStatus.FAILED.value
            document.error_message = message

        session.commit()

    def _parse_document(self, document: Document) -> list[DocumentNode]:
        """根据上传文件的扩展名分发到对应解析器。"""

        path = Path(document.storage_path)
        ext = document.file_ext.lower()
        if ext == "txt":
            return self._parse_plain_text(str(document.id), path)
        if ext == "md":
            return self._parse_markdown(str(document.id), path)
        if ext == "docx":
            return self._parse_docx(str(document.id), path)
        if ext == "pdf":
            return self._parse_pdf(str(document.id), path)
        raise ValueError(f"Unsupported file extension for indexing: {ext}")

    def _parse_plain_text(self, document_id: str, path: Path) -> list[DocumentNode]:
        """解析 TXT，按空行切分段落。"""

        text = path.read_text(encoding="utf-8")
        paragraphs = [item.strip() for item in re.split(r"\n\s*\n", text) if item.strip()]
        return [
            DocumentNode(
                node_id=f"{document_id}-txt-{index}",
                page_no=None,
                section_path=[],
                text=paragraph,
                block_type="paragraph",
            )
            for index, paragraph in enumerate(paragraphs, start=1)
        ]

    def _parse_markdown(self, document_id: str, path: Path) -> list[DocumentNode]:
        """解析 Markdown，并在保留标题层级的同时产出段落 nodes。"""

        lines = path.read_text(encoding="utf-8").splitlines()
        nodes: list[DocumentNode] = []
        buffer: list[str] = []
        section_path: list[str] = []
        node_index = 0

        def flush() -> None:
            nonlocal buffer, node_index
            text = "\n".join(buffer).strip()
            if not text:
                buffer = []
                return

            node_index += 1
            nodes.append(
                DocumentNode(
                    node_id=f"{document_id}-md-{node_index}",
                    page_no=None,
                    section_path=section_path.copy(),
                    text=text,
                    block_type="paragraph",
                )
            )
            buffer = []

        for raw_line in lines:
            line = raw_line.rstrip()
            heading_match = re.match(r"^(#{1,6})\s+(.*)$", line)
            if heading_match:
                flush()
                level = len(heading_match.group(1))
                title = heading_match.group(2).strip()
                section_path = section_path[: level - 1]
                section_path.append(title)
                continue

            if not line.strip():
                flush()
                continue
            buffer.append(line)

        flush()
        return nodes

    def _parse_docx(self, document_id: str, path: Path) -> list[DocumentNode]:
        """解析 DOCX 段落，并把 Heading 样式视为章节边界。"""

        if DocxDocument is None:
            raise RuntimeError("python-docx is not installed.")

        doc = DocxDocument(path)
        nodes: list[DocumentNode] = []
        section_path: list[str] = []
        node_index = 0

        for paragraph in doc.paragraphs:
            text = paragraph.text.strip()
            if not text:
                continue

            style_name = paragraph.style.name if paragraph.style is not None else ""
            if style_name.lower().startswith("heading"):
                parts = style_name.split()
                level = 1
                if len(parts) > 1 and parts[1].isdigit():
                    level = int(parts[1])
                section_path = section_path[: level - 1]
                section_path.append(text)
                continue

            node_index += 1
            nodes.append(
                DocumentNode(
                    node_id=f"{document_id}-docx-{node_index}",
                    page_no=None,
                    section_path=section_path.copy(),
                    text=text,
                    block_type="paragraph",
                )
            )

        return nodes

    def _parse_pdf(self, document_id: str, path: Path) -> list[DocumentNode]:
        """使用 PyMuPDF 按页解析 PDF 文本块。"""

        if fitz is None:
            raise RuntimeError("PyMuPDF is not installed.")

        pdf = fitz.open(path)
        nodes: list[DocumentNode] = []
        node_index = 0
        try:
            for page_no, page in enumerate(pdf, start=1):
                for block in page.get_text("blocks"):
                    text = block[4].strip()
                    if not text:
                        continue
                    node_index += 1
                    nodes.append(
                        DocumentNode(
                            node_id=f"{document_id}-pdf-{node_index}",
                            page_no=page_no,
                            section_path=[],
                            text=text,
                            block_type="paragraph",
                        )
                    )
        finally:
            pdf.close()

        return nodes

    def _clean_nodes(self, nodes: list[DocumentNode]) -> list[DocumentNode]:
        """标准化空白字符，并为每个 node 计算全局字符区间。"""

        cleaned_nodes: list[DocumentNode] = []
        cursor = 0

        for node in nodes:
            text = self._clean_text(node.text)
            if not text:
                continue
            node.char_start = cursor
            node.char_end = cursor + len(text)
            node.text = text
            cursor = node.char_end + 1
            cleaned_nodes.append(node)

        return cleaned_nodes

    def _clean_text(self, text: str) -> str:
        """压缩噪声空白字符，同时保留有意义的换行。"""

        text = text.replace("\r\n", "\n").replace("\r", "\n")
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
        meaningful_lines = [line for line in lines if line]
        return "\n".join(meaningful_lines).strip()

    def _build_chunks(self, filename: str, nodes: list[DocumentNode]) -> list[ChunkDraft]:
        """把清洗后的 nodes 转成带检索元数据的 chunk 记录。"""

        chunks: list[ChunkDraft] = []
        for node in nodes:
            for chunk_text in self._split_text(node.text):
                token_count = self._estimate_tokens(chunk_text)
                page_label = f" p.{node.page_no}" if node.page_no else ""
                section_label = " / ".join(node.section_path) if node.section_path else ""
                suffix = f" {section_label}" if section_label else ""
                content_hash = hashlib.sha256(chunk_text.encode("utf-8")).hexdigest()
                chunks.append(
                    ChunkDraft(
                        page_no=node.page_no,
                        section_path=node.section_path.copy(),
                        char_start=node.char_start,
                        char_end=node.char_start + len(chunk_text),
                        token_count=token_count,
                        content=chunk_text,
                        content_preview=chunk_text[:200],
                        source_label=f"{filename}{page_label}{suffix}".strip(),
                        content_hash=content_hash,
                        block_type=node.block_type,
                    )
                )

        return chunks

    def _split_text(self, text: str) -> list[str]:
        """把长文本切成接近目标 token 大小、且彼此重叠的 chunks。"""

        target_tokens = max(1, self.settings.chunk_target_tokens)
        overlap_tokens = max(0, self.settings.chunk_overlap_tokens)
        if self._estimate_tokens(text) <= target_tokens:
            return [text]

        segments = [segment.strip() for segment in re.split(r"(?<=[。！？.!?])\s+|\n+", text) if segment.strip()]
        if not segments:
            return [text]

        chunks: list[str] = []
        current_parts: list[str] = []
        current_tokens = 0

        for segment in segments:
            segment_tokens = self._estimate_tokens(segment)
            if segment_tokens > target_tokens:
                if current_parts:
                    chunks.append(" ".join(current_parts).strip())
                    current_parts = []
                    current_tokens = 0
                chunks.extend(self._split_long_segment(segment, target_tokens, overlap_tokens))
                continue

            if current_parts and current_tokens + segment_tokens > target_tokens:
                chunks.append(" ".join(current_parts).strip())
                overlap_text = self._tail_for_overlap(chunks[-1], overlap_tokens)
                current_parts = [overlap_text, segment] if overlap_text else [segment]
                current_tokens = self._estimate_tokens(" ".join(current_parts))
                continue

            current_parts.append(segment)
            current_tokens += segment_tokens

        if current_parts:
            chunks.append(" ".join(current_parts).strip())

        return [chunk for chunk in chunks if chunk]

    def _split_long_segment(self, text: str, target_tokens: int, overlap_tokens: int) -> list[str]:
        """当单个 segment 仍然过长时使用的兜底切分逻辑。"""

        words = text.split()
        if not words:
            return [text]

        approx_words_per_token = 0.75
        window_size = max(1, int(target_tokens * approx_words_per_token))
        overlap_words = max(0, int(overlap_tokens * approx_words_per_token))
        step_words = max(1, window_size - overlap_words)

        chunks: list[str] = []
        index = 0
        while index < len(words):
            chunk = " ".join(words[index : index + window_size]).strip()
            if chunk:
                chunks.append(chunk)
            index += step_words

        return chunks

    def _tail_for_overlap(self, text: str, overlap_tokens: int) -> str:
        """提取尾部文本，作为下一个 chunk 的 overlap。"""

        if overlap_tokens <= 0:
            return ""
        words = text.split()
        approx_words_per_token = 0.75
        overlap_words = max(1, int(overlap_tokens * approx_words_per_token))
        return " ".join(words[-overlap_words:]).strip()

    def _estimate_tokens(self, text: str) -> int:
        """优先用 tiktoken 估算 token 数；不可用时退化为启发式估算。"""

        if not text:
            return 0

        if tiktoken is not None:
            try:
                encoding = tiktoken.get_encoding("cl100k_base")
                return len(encoding.encode(text))
            except Exception:  # pragma: no cover
                pass

        return max(1, len(text) // 4)

    def _replace_document_chunks(self, session: Session, document: Document, chunks: list[ChunkDraft]) -> None:
        """删除文档旧的 chunks/embeddings，再写入新 chunks。"""

        existing_chunk_ids = list(session.scalars(select(Chunk.id).where(Chunk.document_id == document.id)))
        if existing_chunk_ids:
            session.execute(delete(ChunkEmbedding).where(ChunkEmbedding.chunk_id.in_(existing_chunk_ids)))
            session.execute(delete(Chunk).where(Chunk.document_id == document.id))
            session.flush()

        for chunk_index, chunk in enumerate(chunks):
            session.add(
                Chunk(
                    knowledge_base_id=document.knowledge_base_id,
                    document_id=document.id,
                    chunk_index=chunk_index,
                    page_no=chunk.page_no,
                    section_path=chunk.section_path,
                    char_start=chunk.char_start,
                    char_end=chunk.char_end,
                    token_count=chunk.token_count,
                    content=chunk.content,
                    content_preview=chunk.content_preview,
                    source_label=chunk.source_label,
                    content_hash=chunk.content_hash,
                    block_type=chunk.block_type,
                )
            )
        session.commit()

    def _replace_embeddings(
        self,
        session: Session,
        document: Document,
        resolved_model,
        vectors: list[list[float]],
    ) -> None:
        """替换已存储 embeddings，保证它们和最新 chunks 保持一致。"""

        chunk_rows = list(
            session.scalars(
                select(Chunk)
                .where(Chunk.document_id == document.id)
                .order_by(Chunk.chunk_index.asc())
            )
        )
        if len(chunk_rows) != len(vectors):
            raise ValueError("Chunk and embedding vector counts do not match.")

        session.execute(delete(ChunkEmbedding).where(ChunkEmbedding.chunk_id.in_([chunk.id for chunk in chunk_rows])))
        session.flush()

        for chunk, vector in zip(chunk_rows, vectors, strict=True):
            session.add(
                ChunkEmbedding(
                    chunk_id=chunk.id,
                    knowledge_base_id=document.knowledge_base_id,
                    provider_key=resolved_model.provider_key,
                    model_key=resolved_model.model_key,
                    model_name=resolved_model.model_name,
                    api_base_url=resolved_model.base_url,
                    embedding_version=1,
                    vector_dim=len(vector),
                    embedding=vector,
                    is_active=True,
                )
            )
        session.commit()


def create_indexing_service(session_factory: sessionmaker) -> IndexingService:
    return IndexingService(session_factory, get_settings(), get_embedding_service())


def get_indexing_service() -> IndexingService:
    return create_indexing_service(get_session_factory())
