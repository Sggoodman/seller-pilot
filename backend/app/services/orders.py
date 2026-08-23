"""订单查询服务：分页、筛选（AI 工具 query_orders 复用）。"""

from datetime import date, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Order, Product


def query_orders(
    db: Session,
    keyword: str = "",
    site: str = "",
    status: str = "",
    start_date: date | None = None,
    end_date: date | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    q = db.query(Order, Product).join(Product, Order.product_id == Product.id)
    if keyword:
        q = q.filter((Order.order_no.ilike(f"%{keyword}%")) | (Product.sku.ilike(f"%{keyword}%"))
                     | (Product.name.ilike(f"%{keyword}%")))
    if site:
        q = q.filter(Order.site == site)
    if status:
        q = q.filter(Order.status == status)
    if start_date:
        q = q.filter(Order.order_date >= start_date)
    if end_date:
        q = q.filter(Order.order_date <= end_date)

    total = q.count()
    rows = (
        q.order_by(Order.order_date.desc(), Order.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = [
        {
            "id": o.id, "order_no": o.order_no, "product_id": o.product_id,
            "sku": p.sku, "product_name": p.name, "site": o.site,
            "quantity": o.quantity, "amount": float(o.amount),
            "status": o.status, "order_date": o.order_date,
        }
        for o, p in rows
    ]
    return items, total


def sales_by(
    db: Session,
    days: int | None = None,
    sku: str | None = None,
    site: str | None = None,
    group_by: str = "day",  # day | site | category | product
) -> list[dict]:
    """销量聚合（AI 工具 query_sales 的唯一实现）。"""
    q = db.query(Order, Product).join(Product, Order.product_id == Product.id).filter(
        Order.status != "cancelled")
    if days:
        q = q.filter(Order.order_date >= date.today() - timedelta(days=days - 1))
    if sku:
        q = q.filter(Product.sku.ilike(f"%{sku}%"))
    if site:
        q = q.filter(Order.site == site.upper())

    if group_by == "site":
        q = q.group_by(Order.site)
        rows = q.with_entities(
            Order.site, func.sum(Order.quantity), func.sum(Order.amount)).all()
        return [{"site": r[0], "quantity": int(r[1]), "sales": float(r[2])} for r in rows]
    if group_by == "category":
        q = q.group_by(Product.category)
        rows = q.with_entities(
            Product.category, func.sum(Order.quantity), func.sum(Order.amount)).all()
        return [{"category": r[0], "quantity": int(r[1]), "sales": float(r[2])} for r in rows]
    if group_by == "product":
        q = q.group_by(Product.sku)
        rows = q.with_entities(
            Product.sku, func.sum(Order.quantity), func.sum(Order.amount)).all()
        return [{"sku": r[0], "quantity": int(r[1]), "sales": round(float(r[2]), 2)} for r in rows]
    # 默认按日
    q = q.group_by(Order.order_date).order_by(Order.order_date)
    rows = q.with_entities(
        Order.order_date, func.sum(Order.quantity), func.sum(Order.amount)).all()
    return [{"date": str(r[0]), "quantity": int(r[1]), "sales": round(float(r[2]), 2)} for r in rows]
