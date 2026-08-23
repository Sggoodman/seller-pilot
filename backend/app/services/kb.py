"""知识库服务：文本分块、向量化入库（RAG 写路径）、pgvector 余弦检索（读路径）。"""

from sqlalchemy.orm import Session

from app.agent.llm import embed_texts
from app.models import Document, DocumentChunk

CHUNK_SIZE = 500  # 字符
CHUNK_OVERLAP = 50


def split_text(content: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """滑窗分块：中文按字符数切，保留重叠以维持语义连续。"""
    content = content.strip()
    if not content:
        return []
    chunks = []
    step = max(1, size - overlap)
    for start in range(0, len(content), step):
        piece = content[start : start + size]
        if piece.strip():
            chunks.append(piece)
        if start + size >= len(content):
            break
    return chunks


def index_document_text(
    db: Session, title: str, file_type: str, content: str, uploaded_by: int | None = None
) -> Document:
    """新建文档并完成分块 + 向量化入库。"""
    chunks = split_text(content)
    if not chunks:
        raise ValueError("文档内容为空，无法入库")
    vectors = embed_texts(chunks)

    doc = Document(title=title, file_type=file_type, status="indexing", uploaded_by=uploaded_by)
    db.add(doc)
    db.flush()
    for i, (piece, vec) in enumerate(zip(chunks, vectors, strict=True)):
        db.add(DocumentChunk(document_id=doc.id, chunk_index=i, content=piece, embedding=vec))
    doc.chunk_count = len(chunks)
    doc.status = "indexed"
    db.flush()
    return doc


def rebuild_index(db: Session, doc: Document) -> Document:
    """对 pending/failed 文档重建索引（内容取已存的 chunks 原文拼接）。"""
    contents = [c.content for c in sorted(
        db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).all(),
        key=lambda c: c.chunk_index)]
    db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete()
    db.flush()
    chunks = split_text("\n".join(contents))
    vectors = embed_texts(chunks)
    for i, (piece, vec) in enumerate(zip(chunks, vectors, strict=True)):
        db.add(DocumentChunk(document_id=doc.id, chunk_index=i, content=piece, embedding=vec))
    doc.chunk_count = len(chunks)
    doc.status = "indexed"
    db.flush()
    return doc


def search_chunks(db: Session, query: str, top_k: int = 5) -> list[dict]:
    """余弦相似度检索，返回带出处与相似度的命中块。"""
    vec = embed_texts([query])[0]
    rows = (
        db.query(
            DocumentChunk,
            Document.title,
            DocumentChunk.embedding.cosine_distance(vec).label("dist"),
        )
        .join(Document, DocumentChunk.document_id == Document.id)
        .filter(DocumentChunk.embedding.isnot(None), Document.status == "indexed")
        .order_by("dist")
        .limit(top_k)
        .all()
    )
    return [
        {
            "document_id": chunk.document_id,
            "title": title,
            "chunk_index": chunk.chunk_index,
            "content": chunk.content,
            "similarity": round(1 - dist, 4),
        }
        for chunk, title, dist in rows
    ]
