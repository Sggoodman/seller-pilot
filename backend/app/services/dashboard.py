"""看板数据服务：KPI、趋势、品类占比、Top 产品。"""

from datetime import date, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Inventory, Order, Product

VALID_STATUS = Order.status != "cancelled"  # 销售口径：已发货+已退款


def summary(db: Session) -> dict:
    today = date.today()
    month_start = today.replace(day=1)

    def sales_of(start: date | None = None, end: date | None = None) -> float:
        q = db.query(func.coalesce(func.sum(Order.amount), 0)).filter(VALID_STATUS)
        if start:
            q = q.filter(Order.order_date >= start)
        if end:
            q = q.filter(Order.order_date <= end)
        return round(float(q.scalar()), 2)

    today_orders = db.query(func.count(Order.id)).filter(
        Order.order_date == today, VALID_STATUS).scalar()
    today_refund = round(float(db.query(func.coalesce(func.sum(Order.amount), 0)).filter(
        Order.order_date == today, Order.status == "refunded").scalar()), 2)
    low = db.query(func.count(Inventory.id)).filter(
        Inventory.on_hand + Inventory.in_transit < Inventory.safety_stock).scalar()
    return {
        "today_sales": sales_of(start=today),
        "today_orders": today_orders,
        "today_refund": today_refund,
        "sku_count": db.query(func.count(Product.id)).scalar(),
        "low_stock_count": low,
        "month_sales": sales_of(start=month_start),
    }


def trend(db: Session, days: int = 30) -> list[dict]:
    start = date.today() - timedelta(days=days - 1)
    rows = (
        db.query(
            Order.order_date,
            func.coalesce(func.sum(Order.amount), 0),
            func.count(Order.id),
        )
        .filter(Order.order_date >= start, VALID_STATUS)
        .group_by(Order.order_date)
        .order_by(Order.order_date)
        .all()
    )
    by_date = {r[0]: (round(float(r[1]), 2), r[2]) for r in rows}
    out = []
    for i in range(days):
        d = start + timedelta(days=i)
        sales, orders = by_date.get(d, (0.0, 0))
        out.append({"date": d, "sales": sales, "orders": orders})
    return out


def category_share(db: Session, days: int = 30) -> list[dict]:
    start = date.today() - timedelta(days=days - 1)
    rows = (
        db.query(Product.category, func.coalesce(func.sum(Order.amount), 0))
        .join(Order, Order.product_id == Product.id)
        .filter(Order.order_date >= start, VALID_STATUS)
        .group_by(Product.category)
        .order_by(func.sum(Order.amount).desc())
        .all()
    )
    return [{"category": cat, "sales": round(float(amt), 2)} for cat, amt in rows]


def top_products(db: Session, limit: int = 10, days: int = 30) -> list[dict]:
    start = date.today() - timedelta(days=days - 1)
    rows = (
        db.query(
            Product, func.coalesce(func.sum(Order.quantity), 0),
            func.coalesce(func.sum(Order.amount), 0),
        )
        .join(Order, Order.product_id == Product.id)
        .filter(Order.order_date >= start, VALID_STATUS)
        .group_by(Product.id)
        .order_by(func.sum(Order.amount).desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "sku": p.sku, "name": p.name, "category": p.category, "site": p.site,
            "quantity": int(qty), "sales": round(float(amt), 2),
        }
        for p, qty, amt in rows
    ]
