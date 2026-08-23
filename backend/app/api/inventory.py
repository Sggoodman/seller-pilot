"""库存：列表（含预警标记）与更新。"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_admin
from app.db import get_db
from app.models import Inventory, User
from app.schemas import InventoryIn
from app.services import inventory as inv_service

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get("")
def list_inventory(keyword: str = "", site: str = "",
                   _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return inv_service.list_inventory(db, keyword=keyword, site=site)


@router.put("/{product_id}")
def update_inventory(product_id: int, body: InventoryIn,
                     _: User = Depends(require_admin), db: Session = Depends(get_db)):
    inv = db.query(Inventory).filter(Inventory.product_id == product_id).first()
    if inv is None:
        raise HTTPException(404, "库存记录不存在")
    inv.on_hand, inv.in_transit, inv.safety_stock = body.on_hand, body.in_transit, body.safety_stock
    db.commit()
    return {"ok": True}
