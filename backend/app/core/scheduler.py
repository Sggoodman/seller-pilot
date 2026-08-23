"""后台定时任务：库存预警扫描（启动即跑一遍，之后每 6 小时一次）。"""

import asyncio
import contextlib
import logging

from app.db import SessionLocal
from app.services.alerts import scan_low_stock

log = logging.getLogger("sellerpilot.scheduler")

SCAN_INTERVAL = 6 * 3600


async def _scan_loop() -> None:
    while True:
        try:
            with SessionLocal() as db:
                created = scan_low_stock(db)
            if created:
                log.info("定时库存扫描：新增 %d 条预警", created)
        except Exception:  # noqa: BLE001
            log.exception("定时库存扫描失败")
        await asyncio.sleep(SCAN_INTERVAL)


def create_task() -> asyncio.Task:
    return asyncio.create_task(_scan_loop())


def cancel(task: asyncio.Task) -> None:
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        pass
