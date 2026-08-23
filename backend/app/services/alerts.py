"""库存预警：扫描生成预警（幂等，同一 SKU 未处理的预警不重复生成）。"""

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models import Alert, Product
from app.services.inventory import low_stock


def scan_low_stock(db: Session) -> int:
    """全量扫描低库存并生成 open 预警，返回新增数量。"""
    existing = {
        a.product_id for a in db.query(Alert).filter(Alert.status == "open").all()
    }
    created = 0
    for row in low_stock(db):
        if row["product_id"] in existing:
            continue
        db.add(Alert(
            product_id=row["product_id"],
            type="low_stock",
            message=(f"{row['sku']} {row['name']}（{row['site']}站）库存 {row['on_hand']}"
                     f" + 在途 {row['in_transit']}，低于安全库存 {row['safety_stock']}，"
                     f"缺口 {row['gap']} 件"),
        ))
        created += 1
    db.commit()
    return created


def list_alerts(db: Session, status: str = "") -> list[dict]:
    q = db.query(Alert, Product).join(Product, Alert.product_id == Product.id)
    if status:
        q = q.filter(Alert.status == status)
    rows = q.order_by(Alert.status == "resolved", Alert.created_at.desc()).all()
    return [
        {
            "id": a.id, "product_id": a.product_id, "sku": p.sku, "product_name": p.name,
            "site": p.site, "type": a.type, "message": a.message, "status": a.status,
            "created_at": a.created_at, "resolved_at": a.resolved_at,
        }
        for a, p in rows
    ]


def resolve(db: Session, alert_id: int) -> bool:
    a = db.get(Alert, alert_id)
    if a is None:
        return False
    a.status = "resolved"
    a.resolved_at = datetime.now(timezone.utc)
    db.commit()
    return True
