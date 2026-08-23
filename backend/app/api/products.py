"""产品管理：查询所有登录用户可用，写操作仅管理员。"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_admin
from app.db import get_db
from app.models import Inventory, Product, User
from app.schemas import InventoryIn, PageOut, ProductIn, ProductOut

router = APIRouter(prefix="/products", tags=["products"])


def _to_out(db: Session, p: Product) -> ProductOut:
    inv = db.query(Inventory).filter(Inventory.product_id == p.id).first()
    out = ProductOut.model_validate(p)
    if inv:
        out.on_hand, out.in_transit, out.safety_stock = inv.on_hand, inv.in_transit, inv.safety_stock
    return out


@router.get("", response_model=PageOut)
def list_products(
    keyword: str = "", category: str = "", site: str = "",
    page: int = 1, page_size: int = 20,
    _: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    q = db.query(Product)
    if keyword:
        q = q.filter((Product.sku.ilike(f"%{keyword}%")) | (Product.name.ilike(f"%{keyword}%"))
                     | (Product.asin.ilike(f"%{keyword}%")))
    if category:
        q = q.filter(Product.category == category)
    if site:
        q = q.filter(Product.site == site)
    total = q.count()
    rows = q.order_by(Product.sku).offset((page - 1) * page_size).limit(page_size).all()
    return PageOut(items=[_to_out(db, p) for p in rows], total=total,
                   page=page, page_size=page_size)


@router.post("", response_model=ProductOut, status_code=201)
def create_product(body: ProductIn, _: User = Depends(require_admin),
                   db: Session = Depends(get_db)):
    if db.query(Product).filter(Product.sku == body.sku).first():
        raise HTTPException(400, "SKU 已存在")
    p = Product(**body.model_dump())
    db.add(p)
    db.flush()
    db.add(Inventory(product_id=p.id))
    db.commit()
    db.refresh(p)
    return _to_out(db, p)


@router.put("/{product_id}", response_model=ProductOut)
def update_product(product_id: int, body: ProductIn,
                   _: User = Depends(require_admin), db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if p is None:
        raise HTTPException(404, "产品不存在")
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    db.commit()
    db.refresh(p)
    return _to_out(db, p)


@router.delete("/{product_id}")
def delete_product(product_id: int, _: User = Depends(require_admin),
                   db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if p is None:
        raise HTTPException(404, "产品不存在")
    db.delete(p)  # inventory/orders 级联删除
    db.commit()
    return {"ok": True}


@router.get("/categories")
def categories(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Product.category, func.count(Product.id)).group_by(Product.category).all()
    return [{"category": c, "count": n} for c, n in rows]
