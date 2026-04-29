from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.settings import Settings
from app.services.indexing import IndexingService


def test_chunker_adds_overlap(monkeypatch) -> None:
    # Make token estimation deterministic for the unit test.
    import app.services.indexing as indexing_module

    monkeypatch.setattr(indexing_module, "tiktoken", None)

    engine = create_engine("sqlite+pysqlite:///:memory:")
    session_factory = sessionmaker(bind=engine)

    settings = Settings(chunk_target_tokens=15, chunk_overlap_tokens=8)
    service = IndexingService(session_factory, settings, embedding_service=None)  # type: ignore[arg-type]

    text = (
        "a1 a2 a3 a4 a5 a6 a7 a8 a9 a10. "
        "b1 b2 b3 b4 b5 b6 b7 b8 b9 b10. "
        "c1 c2 c3 c4 c5 c6 c7 c8 c9 c10. "
        "d1 d2 d3 d4 d5 d6 d7 d8 d9 d10."
    )
    chunks = service._split_text(text)

    assert len(chunks) >= 2
    # The second chunk should start with overlap from the first chunk.
    assert chunks[1].split()[0] == "b5"
