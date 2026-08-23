"""后端全链路冒烟：登录 → 业务 API → 权限校验 → 看板。

用法：cd backend && uv run python scripts/smoke_api.py [base_url]
"""

import sys

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"

c = httpx.Client(base_url=BASE, timeout=30)
ok, fail = 0, 0


def check(name: str, cond: bool, detail: str = ""):
    global ok, fail
    if cond:
        ok += 1
        print(f"  PASS {name}")
    else:
        fail += 1
        print(f"  FAIL {name} {detail}")


print("== 健康检查 ==")
r = c.get("/api/health")
check("GET /api/health", r.status_code == 200 and r.json()["status"] == "ok")

print("== 认证 ==")
r = c.post("/api/auth/login", json={"username": "admin", "password": "wrong!"})
check("错误密码返回 401", r.status_code == 401)

r = c.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
check("admin 登录", r.status_code == 200 and len(r.json()["token"]) > 30)
admin_token = r.json()["token"]
ah = {"Authorization": f"Bearer {admin_token}"}

r = c.post("/api/auth/login", json={"username": "operator", "password": "op123456"})
check("operator 登录", r.status_code == 200)
op_token = r.json()["token"]
oph = {"Authorization": f"Bearer {op_token}"}

r = c.get("/api/auth/me", headers=ah)
check("GET /me", r.status_code == 200 and r.json()["username"] == "admin")

print("== 权限 ==")
r = c.get("/api/users", headers=oph)
check("operator 访问用户列表被拒 403", r.status_code == 403)
r = c.delete("/api/products/1", headers=oph)
check("operator 删产品被拒 403", r.status_code == 403)
r = c.get("/api/products", headers={"Authorization": "Bearer invalid"})
check("无效 token 401", r.status_code == 401)

print("== 业务 API ==")
r = c.get("/api/products", headers=ah, params={"page_size": 5})
check("产品分页", r.status_code == 200 and r.json()["total"] == 30 and len(r.json()["items"]) == 5)
r = c.get("/api/products", headers=ah, params={"keyword": "SP-HM"})
check("产品搜索", r.json()["total"] >= 10)
r = c.get("/api/inventory", headers=ah)
low = [x for x in r.json() if x["is_low"]]
check("库存列表含预警", len(low) == 7, f"实际低库存 {len(low)}")
r = c.get("/api/orders", headers=ah, params={"page_size": 5})
check("订单分页", r.status_code == 200 and r.json()["total"] > 2000)
r = c.get("/api/orders", headers=ah, params={"site": "US", "status": "refunded", "page_size": 3})
check("订单筛选", r.status_code == 200 and all(
    o["site"] == "US" and o["status"] == "refunded" for o in r.json()["items"]))

print("== 看板 ==")
r = c.get("/api/dashboard/summary", headers=ah)
s = r.json()
check("summary 字段齐全", r.status_code == 200 and all(
    k in s for k in ("today_sales", "today_orders", "low_stock_count", "month_sales")))
r = c.get("/api/dashboard/trend", headers=ah, params={"days": 30})
check("趋势 30 点", len(r.json()) == 30)
r = c.get("/api/dashboard/category", headers=ah)
check("品类占比", r.status_code == 200 and len(r.json()) == 3)
r = c.get("/api/dashboard/top-products", headers=ah)
check("Top 产品", r.status_code == 200 and len(r.json()) == 10)

print(f"\n结果: {ok} 通过, {fail} 失败")
sys.exit(1 if fail else 0)
