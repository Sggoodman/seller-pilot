"""SSE Agent 端到端测试：登录 → 建会话 → 流式提问 → 校验事件序列与工具真实执行。

用法：cd backend && uv run python scripts/smoke_agent.py
"""

import json
import sys

import httpx

BASE = "http://localhost:8000"

c = httpx.Client(base_url=BASE, timeout=300)

r = c.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
h = {"Authorization": f"Bearer {r.json()['token']}"}

sid = c.post("/api/chat/sessions", headers=h).json()["id"]
print(f"会话 {sid} 已创建")

question = sys.argv[1] if len(sys.argv) > 1 else "现在有哪些SKU有断货风险？缺口最大的是哪个？"
print(f"提问: {question}\n--- SSE 事件流 ---")

events: dict[str, list] = {}
with c.stream("POST", f"/api/chat/sessions/{sid}/chat", headers=h,
              json={"content": question}) as resp:
    assert resp.status_code == 200, resp.read()
    cur_event = None
    for line in resp.iter_lines():
        if line.startswith("event: "):
            cur_event = line.removeprefix("event: ")
            events.setdefault(cur_event, [])
        elif line.startswith("data: ") and cur_event:
            data = json.loads(line.removeprefix("data: "))
            events[cur_event].append(data)
            if cur_event == "delta":
                print(data["text"], end="", flush=True)
            else:
                dump = json.dumps(data, ensure_ascii=False)
                print(f"\n[{cur_event}] {dump[:300]}")

print("\n--- 统计 ---")
for k, v in events.items():
    print(f"{k}: {len(v)} 次")
ok = "tool_call" in events and "done" in events and "error" not in events
print("工具调用真实发生:", ok)
sys.exit(0 if ok else 1)
