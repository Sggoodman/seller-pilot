"""预警中心：列表 / 手动扫描 / 处理。"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_admin
from app.db import get_db
from app.models import User
from app.services import alerts as alert_service

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("")
def list_alerts(status: str = "", _: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    return alert_service.list_alerts(db, status=status)


@router.post("/scan")
def scan(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    created = alert_service.scan_low_stock(db)
    return {"created": created}


@router.put("/{alert_id}/resolve")
def resolve(alert_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    if not alert_service.resolve(db, alert_id):
        raise HTTPException(404, "预警不存在")
    return {"ok": True}
