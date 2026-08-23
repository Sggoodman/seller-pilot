"""库存服务：列表（含预警标记）、低库存查询（预警扫描与 AI 工具共用）。"""

from sqlalchemy.orm import Session

from app.models import Inventory, Order, Product


def list_inventory(db: Session, keyword: str = "", site: str = "") -> list[dict]:
    q = db.query(Inventory, Product).join(Product, Inventory.product_id == Product.id)
    if keyword:
        q = q.filter((Product.sku.ilike(f"%{keyword}%")) | (Product.name.ilike(f"%{keyword}%")))
    if site:
        q = q.filter(Product.site == site)
    rows = q.order_by(Product.sku).all()
    return [_row_to_dict(inv, prod) for inv, prod in rows]


def low_stock(db: Session, site: str | None = None) -> list[dict]:
    """在库+在途 低于 安全库存 的 SKU（预警与 AI 工具 query_low_stock 的唯一实现）。"""
    q = db.query(Inventory, Product).join(Product, Inventory.product_id == Product.id).filter(
        Inventory.on_hand + Inventory.in_transit < Inventory.safety_stock
    )
    if site:
        q = q.filter(Product.site == site)
    rows = q.order_by((Inventory.safety_stock - Inventory.on_hand - Inventory.in_transit).desc()).all()
    return [_row_to_dict(inv, prod) for inv, prod in rows]


def _row_to_dict(inv: Inventory, prod: Product) -> dict:
    gap = inv.safety_stock - inv.on_hand - inv.in_transit
    return {
        "product_id": prod.id,
        "sku": prod.sku,
        "name": prod.name,
        "category": prod.category,
        "site": prod.site,
        "on_hand": inv.on_hand,
        "in_transit": inv.in_transit,
        "safety_stock": inv.safety_stock,
        "is_low": gap > 0,
        "gap": max(0, gap),
    }


def avg_daily_sales(db: Session, product_id: int, days: int = 30) -> float:
    from datetime import date, timedelta

    from sqlalchemy import func

    sold = db.query(func.sum(Order.quantity)).filter(
        Order.product_id == product_id,
        Order.order_date >= date.today() - timedelta(days=days),
        Order.status != "cancelled",
    ).scalar() or 0
    return round(sold / days, 2)
