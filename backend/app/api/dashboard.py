"""看板：KPI / 趋势 / 品类占比 / Top 产品。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db import get_db
from app.models import User
from app.services import dashboard as dash

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary")
def summary(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return dash.summary(db)


@router.get("/trend")
def trend(days: int = Query(default=30, ge=7, le=90),
          _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return dash.trend(db, days)


@router.get("/category")
def category(days: int = Query(default=30, ge=7, le=90),
             _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return dash.category_share(db, days)


@router.get("/top-products")
def top_products(limit: int = Query(default=10, le=50), days: int = Query(default=30, ge=7, le=90),
                 _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return dash.top_products(db, limit, days)
