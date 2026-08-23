"""路由汇总。"""

from fastapi import APIRouter

from app.api import alerts, auth, chat, dashboard, inventory, kb, orders, products, reports, users

api_router = APIRouter(prefix="/api")
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(products.router)
api_router.include_router(inventory.router)
api_router.include_router(orders.router)
api_router.include_router(dashboard.router)
api_router.include_router(chat.router)
api_router.include_router(kb.router)
api_router.include_router(alerts.router)
api_router.include_router(reports.router)
