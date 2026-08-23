"""FastAPI 装配入口。"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

import app.models  # noqa: F401  触发模型注册
from app.api import api_router
from app.db import Base, engine


@asynccontextmanager
async def lifespan(_: FastAPI):
    # pgvector 扩展必须先于 create_all（embedding 列依赖 vector 类型）
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)
    from app.core import scheduler

    task = scheduler.create_task()
    yield
    scheduler.cancel(task)


app = FastAPI(title="SellerPilot API", version="0.1.0", lifespan=lifespan)
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # vite dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok"}
