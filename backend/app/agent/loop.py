"""Agent 主循环：OpenAI Responses API 流式 function calling + SSE 事件生成器。

事件协议（前端按 event 分发渲染）：
  start       {"message_id"}                 开始
  delta       {"text"}                       增量正文（逐 token）
  tool_call   {"call_id","name","args"}      模型发起工具调用
  tool_result {"call_id","name","ok","summary"}  工具执行结果摘要
  done        {"message_id"}                 结束
  error       {"message"}                    任意阶段出错
"""

import json
from collections.abc import Generator
from datetime import datetime, timezone

from sqlalchemy.orm import Session

import app.agent.tools.definitions  # noqa: F401  触发工具注册
from app.agent import llm
from app.agent.tools.registry import TOOLS, openai_tool_schemas
from app.models import ChatMessage, ChatSession, User

MAX_ROUNDS = 5
HISTORY_LIMIT = 12  # 滑窗：保留最近 N 条消息（user/assistant/tool 合并计数）
TOOL_RESULT_FEED_LIMIT = 3000  # 工具结果喂给模型的字符上限
TOOL_RESULT_HISTORY_LIMIT = 500  # 历史回放时工具结果的截断长度


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def build_instructions(user: User) -> str:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return (
        "你是 SellerPilot（卖家领航）的 Amazon 运营助手，服务公司内部运营团队。\n"
        f"当前用户：{user.username}；今天：{today}。\n"
        "工作准则：\n"
        "1. 涉及销量、订单、库存、预警、SOP 等事实数据时必须调用工具查询，严禁编造数字。\n"
        "2. 工具没查到就明确说没有数据，并建议用户补充条件。\n"
        "3. 回答用中文，简洁专业；给出数据时注明口径（时间范围/站点）。\n"
        "4. 涉及补货、断货风险时，可基于查询结果给出建议，但说明这是参考建议。"
    )


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit] + "…(截断)"


def load_history(db: Session, session_id: int) -> list[dict]:
    """DB 历史 → Responses API 的 input items（滑窗 + 工具结果截断）。"""
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id.desc())
        .limit(HISTORY_LIMIT)
        .all()
    )
    items: list[dict] = []
    for msg in reversed(rows):
        if msg.role == "user":
            items.append({"role": "user", "content": msg.content or ""})
        elif msg.role == "assistant":
            if msg.content:
                items.append({"role": "assistant", "content": msg.content})
            for tc in msg.tool_calls or []:
                items.append({
                    "type": "function_call",
                    "call_id": tc["call_id"],
                    "name": tc["name"],
                    "arguments": tc["arguments"],
                })
        elif msg.role == "tool":
            items.append({
                "type": "function_call_output",
                "call_id": msg.tool_calls["call_id"] if msg.tool_calls else "",
                "output": _clip(msg.content or "", TOOL_RESULT_HISTORY_LIMIT),
            })
    return items


def execute_tool(name: str, arguments: str) -> tuple[str, bool]:
    """执行单个工具，返回 (JSON 结果, 是否成功)。异常不中断循环，交给模型兜底。"""
    spec = TOOLS.get(name)
    if spec is None:
        return json.dumps({"error": f"未知工具 {name}"}, ensure_ascii=False), False
    try:
        args = json.loads(arguments or "{}")
        result = spec.fn(**args)
        return json.dumps(result, ensure_ascii=False, default=str), True
    except Exception as e:  # noqa: BLE001
        return json.dumps({"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False), False


def _summarize_result(payload: str, limit: int = 200) -> str:
    return _clip(payload, limit).replace("\n", " ")


def run_agent(db: Session, session: ChatSession, user: User, user_content: str) -> Generator[str, None, None]:
    """执行一轮对话，产出 SSE 帧序列，结束时持久化全部消息。"""
    db.add(ChatMessage(session_id=session.id, role="user", content=user_content))
    if session.title == "新会话":
        session.title = user_content[:20]
    db.commit()

    yield sse("start", {"session_id": session.id})

    items = load_history(db, session.id)
    pending: list[ChatMessage] = []  # 本轮新增的 assistant/tool 消息
    final_text = ""
    error: str | None = None

    try:
        for round_no in range(MAX_ROUNDS + 1):
            last_round = round_no == MAX_ROUNDS
            kwargs: dict = {
                "instructions": build_instructions(user),
                "input": items,
            }
            if not last_round:
                kwargs["tools"] = openai_tool_schemas()
            else:  # 轮次用尽：不带工具强制收尾
                items.append({"role": "user",
                              "content": "（系统提示：请直接基于以上已获取的信息回答，不要再调用工具）"})

            text_parts: list[str] = []
            calls: list[dict] = []
            stream = llm.chat_stream(**kwargs)
            for ev in stream:
                et = ev.type
                if et == "response.output_text.delta":
                    text_parts.append(ev.delta)
                    yield sse("delta", {"text": ev.delta})
                elif et == "response.output_item.done" and getattr(ev.item, "type", "") == "function_call":
                    calls.append({
                        "call_id": ev.item.call_id,
                        "name": ev.item.name,
                        "arguments": ev.item.arguments or "{}",
                    })
            final_text = "".join(text_parts)

            if not calls:
                break

            # 记录 assistant 的工具调用消息，并把 function_call items 回传给下一轮
            pending.append(ChatMessage(
                session_id=session.id, role="assistant", content="".join(text_parts) or None,
                tool_calls=calls))
            for call in calls:
                items.append({
                    "type": "function_call",
                    "call_id": call["call_id"],
                    "name": call["name"],
                    "arguments": call["arguments"],
                })
                yield sse("tool_call", {
                    "call_id": call["call_id"], "name": call["name"],
                    "args": json.loads(call["arguments"] or "{}"),
                })
                payload, ok = execute_tool(call["name"], call["arguments"])
                yield sse("tool_result", {
                    "call_id": call["call_id"], "name": call["name"], "ok": ok,
                    "summary": _summarize_result(payload),
                })
                pending.append(ChatMessage(
                    session_id=session.id, role="tool", tool_name=call["name"],
                    tool_calls={"call_id": call["call_id"]},
                    content=_clip(payload, 8000)))
                items.append({
                    "type": "function_call_output",
                    "call_id": call["call_id"],
                    "output": _clip(payload, TOOL_RESULT_FEED_LIMIT),
                })
    except Exception as e:  # noqa: BLE001
        error = f"模型调用失败: {e}"

    # 持久化
    if final_text:
        pending.append(ChatMessage(session_id=session.id, role="assistant", content=final_text))
    if pending or error:
        db.add_all(pending)
        db.commit()

    if error:
        yield sse("error", {"message": error})
    else:
        yield sse("done", {"session_id": session.id, "title": session.title})
