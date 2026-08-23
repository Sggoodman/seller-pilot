"""种子数据：演示账号、30 个 SKU、90 天带趋势订单、低库存、预警、内置 SOP 文档。

运行：cd backend && uv run python -m app.seed
重复运行会清空业务表后重建（演示项目，安全抹掉）。
"""

import random
import string
from datetime import date, timedelta

import bcrypt
from sqlalchemy import delete, func, text

from app.db import Base, SessionLocal, engine
import app.models as m

random.seed(42)  # 可复现的演示数据

TODAY = date.today()
DAYS = 90

# (品类, 名称, 站点, 价格, 日均基础销量)
CATALOG = [
    # 家居 12
    ("家居", "纳米双面胶带 3米装", "US", 9.99, 14),
    ("家居", "旋转收纳置物架 白色", "US", 25.99, 6),
    ("家居", "免打孔浴室置物架", "US", 19.99, 8),
    ("家居", "静音扫针挂钟 12英寸", "UK", 22.99, 4),
    ("家居", "防滑进门地垫 80x120", "DE", 17.99, 6),
    ("家居", "玻璃密封食物罐 三件套", "US", 29.99, 5),
    ("家居", "可折叠脏衣篮 大容量", "US", 15.99, 7),
    ("家居", "磁吸厨房刀架", "US", 34.99, 3),
    ("家居", "硅胶锅铲五件套 耐高温", "DE", 24.99, 5),
    ("家居", "LED 台式化妆镜 带灯", "US", 39.99, 6),          # 滞销剧本主角
    ("家居", "伸缩式晾衣杆 不锈钢", "JP", 27.99, 3),
    ("家居", "抽屉分隔收纳盒 16格", "US", 13.99, 9),
    # 宠物 10
    ("宠物", "宠物自动循环饮水机 2L", "US", 32.99, 5),          # 增长剧本主角
    ("宠物", "剑麻猫爬架 中型", "US", 49.99, 3),
    ("宠物", "宠物针梳 除毛神器", "US", 11.99, 12),
    ("宠物", "狗狗慢食碗 防滑底座", "UK", 14.99, 8),
    ("宠物", "狗狗四脚雨衣 反光条", "DE", 18.99, 6),
    ("宠物", "半封闭猫窝 四季通用", "US", 26.99, 7),
    ("宠物", "太空舱宠物背包 透气", "US", 45.99, 4),
    ("宠物", "宠物电动指甲磨", "US", 21.99, 6),
    ("宠物", "宠物自动喂食器 定时", "US", 55.99, 3),
    ("宠物", "耐咬宠物玩具球 弹力", "JP", 8.99, 15),
    # 户外 8
    ("户外", "便携折叠露营椅 承重150kg", "US", 35.99, 5),
    ("户外", "折叠便携烧烤架 不锈钢", "US", 42.99, 4),
    ("户外", "碳纤维登山杖 两节", "DE", 38.99, 4),
    ("户外", "加厚防潮野餐垫 200x200", "US", 23.99, 7),
    ("户外", "铝合金户外折叠桌", "US", 47.99, 3),
    ("户外", "车载保温箱 25L", "US", 52.99, 3),
    ("户外", "可充电露营灯 三档调光", "UK", 16.99, 9),
    ("户外", "户外防水压缩收纳袋", "DE", 12.99, 8),
]

GROWTH_SKU_INDEX = 12   # 宠物自动饮水机：近 30 天销量爬升
DECLINE_SKU_INDEX = 9   # LED 化妆镜：近 45 天滞销
LOW_STOCK_INDEXES = [12, 0, 3, 14, 22, 26, 7]  # 故意低于安全库存的 SKU（含爆品断货风险）

SOP_DOCS = [
    (
        "退货与退款处理 SOP",
        """一、适用范围：本 SOP 适用于美国站、英国站、德国站、日本站的 FBA 与 FBM 订单退货退款处理，客服团队须严格执行。
二、退货时效标准：自配送（FBM）订单买家可在收货后 30 天内申请退货；FBA 订单按亚马逊平台政策默认支持 30 天退货，超 30 天的请求需人工审核。客单价低于 15 美元的 FBA 退货可直接退款不要求退货（平台规则），无需主管审批。
三、退款审批权限：单笔退款金额 50 美元以下，客服专员可直接操作；50 至 200 美元需客服主管审批；200 美元以上需运营经理书面确认。所有退款须在订单系统登记原因分类（质量问题/物流破损/描述不符/买家无理由）。
四、退货商品处置：退回商品由仓库质检评级，A 级（未拆封）可二次销售入正品库；B 级（轻微使用痕迹）转售折扣渠道；C 级（损坏）拍照留证后报废，并在系统登记损耗。质量问题退货率超过 5% 的 SKU 须在周会上评审。
五、退款时效承诺：审核通过后 24 小时内完成退款操作，退款到账周期以支付渠道为准（通常 3-5 个工作日）。""",
    ),
    (
        "FBA 补货与发货流程",
        """一、补货点计算：安全库存 = 日均销量 × 补货周期 × 1.2。其中美国站海运补货周期按 45 天计，空运按 12 天计；英国站、德国站海运按 50 天计。示例：某 SKU 美国站日均销量 10 件走海运，安全库存 = 10 × 45 × 1.2 = 540 件。
二、补货触发：库存系统每日 8 点自动比对在库数量与安全库存，低于安全库存即生成预警，运营须在 24 小时内确认补货计划并在采购系统下单。
三、头程物流选择：单票货值 3000 美元以上或断货风险高的走空运；常规补货走海运快船。所有出货须在系统录入箱唛、箱数、毛重与追踪号。
四、入库标签规范：FNSKU 标签必须覆盖原条码，每箱外侧贴箱唛并标注箱号/总箱数。混装SKU必须使用厂家整箱+混装箱标识，避免亚马逊仓库拒收。
五、绩效指标：补货及时率目标 95% 以上，断货 SKU 数量月度不超过 2 个，入库上架平均时长控制在到港后 7 天内。""",
    ),
    (
        "广告投放与预算规范",
        """一、投放原则：新品上架两周内开启自动广告采集关键词，数据积累期 ACoS（广告成本销售比）不设上限；成长期 ACoS 目标控制在 25% 以内；成熟期核心关键词 ACoS 目标 15% 以内。
二、预算分级：日预算 50 美元以下的广告活动运营可自主调整；50 至 200 美元需广告组主管确认；200 美元以上为战略性活动（如旺季大促），需运营经理审批。旺季（黑五、网一、Prime Day）前 30 天开始逐步提价抢排名。
三、否词管理：自动广告每周导出搜索词报告，点击超过 10 次无转化的词加入否定词表；精准词表现优异的移入手动广告并跟踪排名。
四、违规红线：禁止刷单、禁止操纵评论、禁止站外折扣码无报备投放，违反者按公司制度处理。
五、数据回报：广告周报每周一 10 点前发出，包含花费、销售额、ACoS、自然订单占比、Top10 关键词表现。""",
    ),
    (
    "差评与客户邮件处理指引",
    """一、响应时效：买家邮件与差评须在 24 小时内首次响应，节假日顺延但不超过 48 小时。差评处理时效直接影响账户健康指标（Customer Service Rating）。
二、差评处理流程：先在订单系统检索买家订单号核实购买记录；通过站内信或官方渠道礼貌沟通，了解差评原因（质量/物流/描述不符）；根据补偿阶梯提供方案。禁止使用返现换取好评（违反平台政策）。
三、补偿阶梯：10 美元以内商品可直接补发或全额退款；10 至 50 美元商品可部分退款（最高 50%）或换新；50 美元以上须主管审批补偿方案。
四、产品评论被恶意攻击（同 IP 批量差评、竞对攻击特征）时，收集证据提交平台申诉，并同步运营经理。
五、月度复盘：客服每月输出差评原因 Top5 报表，质量问题占比超 30% 的品类由产品团队限期整改。""",
    ),
]


CATEGORY_PREFIX = {"家居": "HM", "宠物": "CW", "户外": "HW"}


def rand_asin() -> str:
    return "B0" + "".join(random.choices(string.ascii_uppercase + string.digits, k=8))


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def daily_factor(day: date, sku_index: int, base: float) -> float:
    """构造有故事感的销量曲线：周末高峰 + 爆品增长 + 滞销下滑。"""
    f = base
    if day.weekday() >= 5:  # 周末
        f *= 1.6
    days_ago = (TODAY - day).days
    if sku_index == GROWTH_SKU_INDEX and days_ago < 30:
        f *= 1.5 + (30 - days_ago) / 30 * 1.8  # 近 30 天从 1.5x 爬到 3.3x
    if sku_index == DECLINE_SKU_INDEX and days_ago < 45:
        f *= 0.2 + days_ago / 45 * 0.8  # 近 45 天滑到 0.2x（滞销积压）
    # 大促脉冲：60 天前假设有会员日
    if days_ago == 60:
        f *= 2.5
    return f


def main():
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)

    db = SessionLocal()
    try:
        for table in (m.Report, m.Alert, m.ChatMessage, m.ChatSession, m.DocumentChunk,
                      m.Document, m.Order, m.Inventory, m.Product, m.AuthToken, m.User):
            db.execute(delete(table))

        users = [
            m.User(username="admin", password_hash=hash_password("admin123"), role="admin"),
            m.User(username="operator", password_hash=hash_password("op123456"), role="operator"),
        ]
        db.add_all(users)
        db.flush()

        products = []
        cat_seq: dict[str, int] = {}
        for cat, name, site, price, base in CATALOG:
            cat_seq[cat] = cat_seq.get(cat, 0) + 1
            p = m.Product(
                sku=f"SP-{CATEGORY_PREFIX[cat]}-{cat_seq[cat]:03d}",
                asin=rand_asin(),
                name=name,
                category=cat,
                site=site,
                price=price,
            )
            products.append(p)
        db.add_all(products)
        db.flush()

        # 订单：90 天、带周末/大促/增长/滞销曲线
        seq = 0
        for d in range(DAYS - 1, -1, -1):
            day = TODAY - timedelta(days=d)
            for idx, p in enumerate(products):
                base = CATALOG[idx][4]
                factor = daily_factor(day, idx, base)
                qty = max(0, int(random.gauss(factor, max(1.0, factor * 0.25))))
                if qty == 0:
                    continue
                seq += 1
                r = random.random()
                status = "refunded" if r < 0.05 else ("cancelled" if r < 0.08 else "shipped")
                db.add(m.Order(
                    order_no=f"SP{day.strftime('%y%m%d')}{seq:05d}",
                    product_id=p.id,
                    site=p.site,
                    quantity=qty,
                    amount=round(float(p.price) * qty, 2),
                    status=status,
                    order_date=day,
                ))
        db.flush()

        # 库存：正常 = 近 30 天日均 × 30~60；安全库存 = 日均 × 14；指定 SKU 压低制造预警
        for idx, p in enumerate(products):
            sold30 = db.query(func.sum(m.Order.quantity)).filter(
                m.Order.product_id == p.id,
                m.Order.order_date >= TODAY - timedelta(days=30),
            ).scalar() or 0
            avg30 = round(sold30 / 30, 2)
            safety = max(5, int(avg30 * 14))
            if idx in LOW_STOCK_INDEXES:
                on_hand = max(0, int(safety * random.uniform(0.15, 0.5)))  # 低于安全线
                # 低库存组一律"尚未补货"，仅爆品饮水机有部分在途但仍有缺口
                in_transit = int(safety * 0.3) if idx == GROWTH_SKU_INDEX else 0
            elif idx == DECLINE_SKU_INDEX:
                on_hand = int(avg30 * 160)  # 滞销积压
                in_transit = 0
            else:
                on_hand = int(avg30 * random.uniform(30, 60)) + safety
                in_transit = int(avg30 * random.uniform(0, 10))
            db.add(m.Inventory(product_id=p.id, on_hand=on_hand,
                               in_transit=in_transit, safety_stock=safety))
        db.flush()

        # 预警：与扫描逻辑一致（在库 + 在途 < 安全库存）
        for inv in db.query(m.Inventory).all():
            if inv.on_hand + inv.in_transit < inv.safety_stock:
                p = db.get(m.Product, inv.product_id)
                db.add(m.Alert(
                    product_id=inv.product_id,
                    type="low_stock",
                    message=f"{p.sku} {p.name}（{p.site}站）库存 {inv.on_hand} + 在途 {inv.in_transit}，"
                            f"低于安全库存 {inv.safety_stock}，缺口 {inv.safety_stock - inv.on_hand - inv.in_transit} 件",
                ))

        # 内置 SOP 文档：embedding 失败则标记 pending，知识库页可重建索引
        try:
            from app.services.kb import index_document_text
            for title, content in SOP_DOCS:
                index_document_text(db, title, "md", content, uploaded_by=users[0].id)
            print(f"已入库 {len(SOP_DOCS)} 篇 SOP 文档（含向量索引）")
        except Exception as e:  # noqa: BLE001
            for title, content in SOP_DOCS:  # 兜底：只存原文不索引
                doc = m.Document(title=title, file_type="md", status="pending",
                                 uploaded_by=users[0].id, chunk_count=0)
                db.add(doc)
                db.flush()
                db.add(m.DocumentChunk(document_id=doc.id, chunk_index=0,
                                       content=content, embedding=None))
            print(f"注意：embedding 不可用（{e}），SOP 以 pending 状态入库，请在知识库页重建索引")

        db.commit()
        order_total = db.query(m.Order).count()
        alert_total = db.query(m.Alert).count()
        print(f"种子数据完成：产品 {len(products)}，订单 {order_total}，预警 {alert_total}")
        print("演示账号：admin/admin123（管理员）、operator/op123456（运营）")
    finally:
        db.close()


if __name__ == "__main__":
    main()
