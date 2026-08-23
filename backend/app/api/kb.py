"""知识库：文档上传（txt/md/pdf）、列表、删除、向量检索测试、索引重建。"""

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_admin
from app.db import get_db
from app.models import Document, DocumentChunk, User
from app.services import kb

router = APIRouter(prefix="/kb", tags=["kb"])

ALLOWED_TYPES = {
    "text/plain": "txt",
    "text/markdown": "md",
    "application/pdf": "pdf",
}


def _extract_text(file: UploadFile) -> tuple[str, str]:
    """返回 (文本, 类型)。pdf 用 pypdf；txt/md 直接读。"""
    ctype = file.content_type or ""
    name = (file.filename or "").lower()
    ftype = ALLOWED_TYPES.get(ctype) or ("pdf" if name.endswith(".pdf")
                                         else "md" if name.endswith(".md") else "txt")
    raw = file.file.read()
    if ftype == "pdf":
        import io

        from pypdf import PdfReader

        try:
            reader = PdfReader(io.BytesIO(raw))
            return "\n".join(page.extract_text() or "" for page in reader.pages), ftype
        except Exception as e:  # noqa: BLE001
            raise HTTPException(400, f"PDF 解析失败: {e}") from e
    try:
        return raw.decode("utf-8"), ftype
    except UnicodeDecodeError as e:
        raise HTTPException(400, "仅支持 UTF-8 编码的 txt/md 文件") from e


@router.get("/documents")
def list_documents(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Document).order_by(Document.id.desc()).all()
    return [
        {
            "id": d.id, "title": d.title, "file_type": d.file_type, "status": d.status,
            "chunk_count": d.chunk_count, "created_at": d.created_at,
            "uploaded_by": d.uploaded_by,
        }
        for d in rows
    ]


@router.post("/documents", status_code=201)
async def upload(file: UploadFile, user: User = Depends(require_admin),
                 db: Session = Depends(get_db)):
    if not file.filename:
        raise HTTPException(400, "缺少文件名")
    text, ftype = _extract_text(file)
    if not text.strip():
        raise HTTPException(400, "文件内容为空或无法提取文本")
    try:
        doc = kb.index_document_text(db, file.filename, ftype, text, uploaded_by=user.id)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    db.commit()
    return {"id": doc.id, "title": doc.title, "chunk_count": doc.chunk_count, "status": doc.status}


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: int, _: User = Depends(require_admin),
                    db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if doc is None:
        raise HTTPException(404, "文档不存在")
    db.query(DocumentChunk).filter(DocumentChunk.document_id == doc_id).delete()
    db.delete(doc)
    db.commit()
    return {"ok": True}


@router.post("/documents/{doc_id}/rebuild")
def rebuild(doc_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if doc is None:
        raise HTTPException(404, "文档不存在")
    kb.rebuild_index(db, doc)
    db.commit()
    return {"id": doc.id, "status": doc.status, "chunk_count": doc.chunk_count}


class SearchIn(BaseModel):
    query: str
    top_k: int = 5


@router.post("/search")
def search(body: SearchIn, user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    return kb.search_chunks(db, body.query, top_k=min(body.top_k, 10))
