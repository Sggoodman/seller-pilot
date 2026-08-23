"""订单：分页查询与手工录入。"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_admin
from app.db import get_db
from app.models import Order, Product, User
from app.schemas import OrderIn, PageOut
from app.services import orders as order_service

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("", response_model=PageOut)
def list_orders(
    keyword: str = "", site: str = "", status: str = "",
    start_date: date | None = None, end_date: date | None = None,
    page: int = 1, page_size: int = Query(default=20, le=100),
    _: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    items, total = order_service.query_orders(
        db, keyword=keyword, site=site, status=status,
        start_date=start_date, end_date=end_date, page=page, page_size=page_size)
    return PageOut(items=items, total=total, page=page, page_size=page_size)


@router.post("", status_code=201)
def create_order(body: OrderIn, _: User = Depends(require_admin),
                 db: Session = Depends(get_db)):
    p = db.get(Product, body.product_id)
    if p is None:
        raise HTTPException(404, "产品不存在")
    import random

    order = Order(
        order_no=f"SP{body.order_date.strftime('%y%m%d')}{random.randint(0, 99999):05d}",
        product_id=p.id,
        site=body.site or p.site,
        quantity=body.quantity,
        amount=round(float(p.price) * body.quantity, 2),
        status=body.status,
        order_date=body.order_date,
    )
    db.add(order)
    db.commit()
    return {"id": order.id, "order_no": order.order_no}
