"""5 个业务工具：纯函数 + 自开 DB session，只依赖 services 层。

Agent 循环与 MCP server 共用这一份实现。
"""

from app.agent.tools.registry import tool
from app.db import SessionLocal
from app.services import dashboard as dash
from app.services import inventory as inv
from app.services import kb
from app.services import orders as ord_service

MAX_RESULT_ITEMS = 15  # 返回给模型的最大行数，防止刷爆上下文


@tool(description="查询产品库存：在库、在途、安全库存及是否低于安全线")
def query_inventory(sku: str = "", site: str = "") -> dict:
    """按 SKU 关键字或站点查询库存明细。

    Args:
        sku: SKU 关键字，支持模糊匹配，可选
        site: 站点代码如 US/UK/DE/JP，可选
    """
    with SessionLocal() as db:
        rows = inv.list_inventory(db, keyword=sku, site=site.upper() if site else "")
    return {"count": len(rows), "inventory": rows[:MAX_RESULT_ITEMS]}


@tool(description="查询低于安全库存的 SKU（断货风险清单），含缺口数量")
def query_low_stock(site: str = "") -> dict:
    """查询在库+在途低于安全库存的 SKU，即需要尽快补货的清单。

    Args:
        site: 站点代码如 US，可选，不传查全部站点
    """
    with SessionLocal() as db:
        rows = inv.low_stock(db, site=site.upper() if site else None)
    return {"count": len(rows), "low_stock": rows[:MAX_RESULT_ITEMS]}


@tool(description="查询销量与销售额聚合，可按日/站点/品类/SKU 分组")
def query_sales(days: int = 30, sku: str = "", site: str = "", group_by: str = "day") -> dict:
    """查询近 N 天销量与销售额（排除已取消订单）。

    Args:
        days: 统计天数，默认 30
        sku: SKU 关键字，可选
        site: 站点代码如 US，可选
        group_by: 分组维度：day（按日）/ site（按站点）/ category（按品类）/ product（按SKU）
    """
    if group_by not in ("day", "site", "category", "product"):
        return {"error": f"group_by 仅支持 day/site/category/product，收到 {group_by}"}
    with SessionLocal() as db:
        rows = ord_service.sales_by(db, days=days, sku=sku or None,
                                    site=site.upper() or None, group_by=group_by)
    return {"days": days, "group_by": group_by, "rows": rows[:MAX_RESULT_ITEMS],
            "note": f"仅展示前 {min(len(rows), MAX_RESULT_ITEMS)} 行" if len(rows) > MAX_RESULT_ITEMS else ""}


@tool(description="查询最近的订单明细列表")
def query_orders(keyword: str = "", status: str = "", days: int = 7, limit: int = 10) -> dict:
    """查询近 N 天订单明细，可按订单号/SKU/名称关键字与状态筛选。

    Args:
        keyword: 订单号、SKU 或产品名称关键字，可选
        status: 订单状态：shipped/refunded/cancelled，可选
        days: 查询近 N 天，默认 7
        limit: 返回条数上限，默认 10，最大 20
    """
    from datetime import date, timedelta

    limit = max(1, min(limit, 20))
    with SessionLocal() as db:
        items, total = ord_service.query_orders(
            db, keyword=keyword, site="", status=status,
            start_date=date.today() - timedelta(days=days - 1),
            page=1, page_size=limit)
    return {"total": total, "orders": items[:limit]}


@tool(description="检索公司内部知识库（SOP/流程/规范），返回最相关的原文片段")
def search_knowledge(query: str, top_k: int = 4) -> dict:
    """在企业知识库中做语义检索，用于回答公司制度、流程、规范类问题。

    Args:
        query: 检索问题，如"超过30天的退货怎么处理"
        top_k: 返回最相关的前 K 个片段，默认 4
    """
    with SessionLocal() as db:
        hits = kb.search_chunks(db, query, top_k=max(1, min(top_k, 8)))
    return {
        "count": len(hits),
        "chunks": [
            {"title": h["title"], "similarity": h["similarity"], "content": h["content"]}
            for h in hits
        ],
    }


@tool(description="获取今日运营概览：销售额、订单量、退款、低库存数等核心 KPI")
def get_today_summary() -> dict:
    """获取今日核心运营指标，无需参数。"""
    with SessionLocal() as db:
        return dash.summary(db)
