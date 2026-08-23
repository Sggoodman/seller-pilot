"""路由汇总。"""

from fastapi import APIRouter

from app.api import auth, dashboard, inventory, orders, products, users

api_router = APIRouter(prefix="/api")
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(products.router)
api_router.include_router(inventory.router)
api_router.include_router(orders.router)
api_router.include_router(dashboard.router)
