"""端点探测：验证智谱编码套餐网关（OpenAI Responses API）的流式工具调用与 embedding。

用法：cd backend && uv run python scripts/check_llm.py
"""

import json
import os
import sys

from openai import OpenAI

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.config import settings  # noqa: E402

assert settings.zai_api_key, "请先设置 ZAI_API_KEY"

chat = OpenAI(api_key=settings.zai_api_key, base_url=settings.zai_base_url)
embed = OpenAI(api_key=settings.zai_api_key, base_url=settings.embed_base_url)

TOOLS = [{
    "type": "function",
    "name": "query_low_stock",
    "description": "查询低于安全库存的SKU",
    "parameters": {
        "type": "object",
        "properties": {"site": {"type": "string", "description": "站点如 US，可选"}},
    },
}]


def probe_stream_tools() -> None:
    print("=== 1. Responses API 流式 + function calling ===")
    collected = ""
    with chat.responses.stream(
        model=settings.zai_model,
        input="查一下美国站哪些SKU缺货",
        tools=TOOLS,
    ) as stream:
        for event in stream:
            et = event.type
            if et == "response.output_text.delta":
                collected += event.delta
            elif "function_call" in et or et == "response.output_item.added":
                print(f"[事件] {et}: {str(event)[:200]}")
    print(f"纯文本输出: {collected[:200]}")


def probe_stream_tools_raw() -> None:
    print("=== 1b. 原始事件流（观察 function_call 事件形态）===")
    events = chat.responses.create(
        model=settings.zai_model,
        input="查一下缺货的SKU，必须调用工具",
        tools=TOOLS,
        stream=True,
    )
    fn_calls: dict[str, dict] = {}
    for ev in events:
        t = ev.type
        if t == "response.output_item.added" and getattr(ev.item, "type", "") == "function_call":
            fc = ev.item
            fn_calls[fc.call_id] = {"name": fc.name, "args": ""}
            print(f"[function_call 开始] call_id={fc.call_id} name={fc.name}")
        elif t == "response.function_call_arguments.delta":
            print(f"[参数增量] {ev.delta}")
        elif t == "response.output_item.done" and getattr(ev.item, "type", "") == "function_call":
            fc = ev.item
            fn_calls[fc.call_id]["args"] = fc.arguments
            print(f"[function_call 完成] {fc.call_id}: {fc.arguments}")
        elif t == "response.completed":
            print("[completed] 输出项数:", len(ev.response.output))
    print(f"汇总: {json.dumps(fn_calls, ensure_ascii=False)}")


def probe_embedding() -> None:
    print("=== 2. embedding ===")
    try:
        resp = embed.embeddings.create(model=settings.embedding_model, input="测试向量化")
        vec = resp.data[0].embedding
        print(f"成功 维度: {len(vec)}")
    except Exception as e:  # noqa: BLE001
        print(f"失败: {e}")


if __name__ == "__main__":
    probe_stream_tools_raw()
    probe_embedding()
