"""AI 日报：列表 / 生成 / 详情。"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_admin
from app.db import get_db
from app.models import Report, User
from app.services import reports as report_service

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("")
def list_reports(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Report).order_by(Report.report_date.desc()).all()
    return [
        {"id": r.id, "report_date": r.report_date, "model": r.model,
         "preview": r.content[:120], "created_at": r.created_at}
        for r in rows
    ]


@router.post("/generate")
def generate(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    report = report_service.generate_daily(db)
    return {"id": report.id, "report_date": report.report_date}


@router.get("/{report_id}")
def get_report(report_id: int, _: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    r = db.get(Report, report_id)
    if r is None:
        raise HTTPException(404, "日报不存在")
    return {"id": r.id, "report_date": r.report_date, "model": r.model,
            "content": r.content, "created_at": r.created_at}
