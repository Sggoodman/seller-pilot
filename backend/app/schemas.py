"""Pydantic 入参/出参模型（v2）。"""

from datetime import date, datetime

from pydantic import BaseModel, Field


# ---- 认证与用户 ----
class LoginIn(BaseModel):
    username: str = Field(min_length=2, max_length=50)
    password: str = Field(min_length=6, max_length=72)


class RegisterIn(LoginIn):
    pass


class UserOut(BaseModel):
    id: int
    username: str
    role: str
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenOut(BaseModel):
    token: str
    user: UserOut


class UserCreateIn(BaseModel):
    username: str = Field(min_length=2, max_length=50)
    password: str = Field(min_length=6, max_length=72)
    role: str = Field(pattern="^(admin|operator)$")


# ---- 产品 ----
class ProductIn(BaseModel):
    sku: str = Field(max_length=50)
    asin: str = Field(default="", max_length=20)
    name: str = Field(max_length=200)
    category: str = Field(max_length=50)
    site: str = Field(max_length=10)
    price: float = Field(gt=0)


class InventoryIn(BaseModel):
    on_hand: int = Field(ge=0)
    in_transit: int = Field(ge=0)
    safety_stock: int = Field(ge=0)


class ProductOut(BaseModel):
    id: int
    sku: str
    asin: str
    name: str
    category: str
    site: str
    price: float
    on_hand: int | None = None
    in_transit: int | None = None
    safety_stock: int | None = None

    model_config = {"from_attributes": True}


class PageOut(BaseModel):
    items: list
    total: int
    page: int
    page_size: int


# ---- 订单 ----
class OrderOut(BaseModel):
    id: int
    order_no: str
    product_id: int
    sku: str
    product_name: str
    site: str
    quantity: int
    amount: float
    status: str
    order_date: date


class OrderIn(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)
    status: str = Field(default="shipped", pattern="^(shipped|refunded|cancelled)$")
    order_date: date
    site: str | None = Field(default=None, max_length=10)


# ---- 看板 ----
class DashboardSummary(BaseModel):
    today_sales: float
    today_orders: int
    today_refund: float
    sku_count: int
    low_stock_count: int
    month_sales: float


class TrendPoint(BaseModel):
    date: date
    sales: float
    orders: int


class CategoryShare(BaseModel):
    category: str
    sales: float


class TopProduct(BaseModel):
    sku: str
    name: str
    category: str
    site: str
    quantity: int
    sales: float
