"""AI 助手：会话管理（属主隔离）+ SSE 流式对话。"""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agent.loop import run_agent, sse
from app.core.security import get_current_user
from app.db import SessionLocal, get_db
from app.models import ChatMessage, ChatSession, User

router = APIRouter(prefix="/chat", tags=["chat"])


def _own_session(db: Session, session_id: int, user: User) -> ChatSession:
    s = db.get(ChatSession, session_id)
    if s is None or s.user_id != user.id:  # 不存在与越权同样 404，避免探测
        raise HTTPException(404, "会话不存在")
    return s


@router.get("/sessions")
def list_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == user.id)
        .order_by(ChatSession.id.desc())
        .all()
    )
    return [{"id": s.id, "title": s.title, "created_at": s.created_at} for s in rows]


@router.post("/sessions", status_code=201)
def create_session(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = ChatSession(user_id=user.id)
    db.add(s)
    db.commit()
    db.refresh(s)
    return {"id": s.id, "title": s.title}


@router.delete("/sessions/{session_id}")
def delete_session(session_id: int, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    _own_session(db, session_id, user)
    db.query(ChatMessage).filter(ChatMessage.session_id == session_id).delete()
    db.query(ChatSession).filter(ChatSession.id == session_id).delete()
    db.commit()
    return {"ok": True}


@router.get("/sessions/{session_id}/messages")
def get_messages(session_id: int, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    _own_session(db, session_id, user)
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id)
        .all()
    )
    return [
        {
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "tool_calls": m.tool_calls,
            "tool_name": m.tool_name,
            "created_at": m.created_at,
        }
        for m in rows
    ]


class ChatIn(BaseModel):
    content: str


@router.post("/sessions/{session_id}/chat")
def chat(session_id: int, body: ChatIn, user: User = Depends(get_current_user),
         db: Session = Depends(get_db)):
    _own_session(db, session_id, user)  # 先用请求级 session 完成属主校验
    content = body.content.strip()
    if not content:
        raise HTTPException(400, "消息不能为空")

    def gen():
        # 流式响应期间请求级 session 已关闭，循环内使用独立连接
        with SessionLocal() as sdb:
            s = sdb.get(ChatSession, session_id)
            try:
                yield from run_agent(sdb, s, user, content)
            except Exception as e:  # noqa: BLE001
                yield sse("error", {"message": f"服务异常: {e}"})

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # 禁用 nginx 缓冲，保证逐 token 到达
        },
    )
