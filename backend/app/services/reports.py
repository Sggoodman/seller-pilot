"""AI 运营日报：汇总当日数据 → LLM 撰写运营分析 → 存档。"""

from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.agent import llm
from app.agent.tools.registry import TOOLS
from app.config import settings
from app.models import Report
from app.services import alerts as alert_service
from app.services import dashboard as dash


def _collect_facts(db: Session, day: date) -> str:
    """调用与 Agent 同源的业务工具取数，保证口径一致。"""
    open_alerts = [a["message"] for a in alert_service.list_alerts(db, status="open")]
    yesterday = date.today() - timedelta(days=1)
    facts = {
        "今日KPI": TOOLS["get_today_summary"].fn(),
        "近7日按站点销量": TOOLS["query_sales"].fn(days=7, group_by="site"),
        "近7日Top产品": TOOLS["query_sales"].fn(days=7, group_by="product"),
        "低库存清单": TOOLS["query_low_stock"].fn(),
        "未处理预警数": len(open_alerts),
        "对比参考日": str(yesterday),
    }
    import json

    return json.dumps(facts, ensure_ascii=False, default=str)


PROMPT_TEMPLATE = """你是 Amazon 跨境电商团队的资深运营经理。以下是系统自动统计的当日业务数据（JSON）：

{facts}

请撰写今日运营日报（markdown 格式），要求：
1. 开头 3-5 条「核心指标速览」（加粗关键数字）；
2. 「销售分析」：对比站点表现，指出增长与下滑；
3. 「库存与预警」：点名断货风险最高的 SKU 并给出补货优先级建议；
4. 「风险与行动建议」：2-3 条可执行的明日行动项；
5. 全文中文，总长 400-700 字，数字必须来自上述数据，不得编造。"""


def generate_daily(db: Session, day: date | None = None) -> Report:
    day = day or date.today()
    existing = db.query(Report).filter(Report.report_date == day).first()
    if existing is not None:
        # 当日重复生成即覆盖更新
        db.delete(existing)
        db.commit()

    content = llm.chat(
        instructions="你是资深 Amazon 运营经理，输出为 markdown 日报。",
        input=PROMPT_TEMPLATE.format(facts=_collect_facts(db, day)),
    )
    report = Report(report_date=day, content=content, model=settings.zai_model)
    db.add(report)
    db.commit()
    db.refresh(report)
    return report
