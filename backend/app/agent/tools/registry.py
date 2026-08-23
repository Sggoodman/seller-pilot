"""工具注册表：@tool 装饰器从「函数签名 + docstring」生成 JSON Schema。

单一事实来源原则：同一份注册表同时驱动
- Agent 的 OpenAI function calling（本目录 definitions.py）
- MCP server 的工具暴露（backend/mcp_server.py）
"""

import inspect
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import get_type_hints

_PY_TO_JSON: dict[type, str] = {str: "string", int: "integer", float: "number", bool: "boolean"}


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict  # JSON Schema
    fn: Callable
    param_docs: dict[str, str] = field(default_factory=dict)


TOOLS: dict[str, ToolSpec] = {}


def _parse_args_doc(doc: str) -> dict[str, str]:
    """解析 Google 风格 docstring 的 Args: 段为 {参数名: 描述}。"""
    docs: dict[str, str] = {}
    if not doc:
        return docs
    in_args = False
    for line in doc.splitlines():
        stripped = line.strip()
        if stripped == "Args:":
            in_args = True
            continue
        if in_args:
            if not stripped:
                continue
            m = re.match(r"^(\w+):\s*(.+)$", stripped)
            if m:
                docs[m.group(1)] = m.group(2)
            elif not re.match(r"^(\w+)", stripped):
                break  # 离开 Args 段
    return docs


def tool(description: str) -> Callable:
    """注册函数为业务工具。参数类型取自签名，参数描述取自 docstring 的 Args: 段。"""

    def deco(fn: Callable) -> Callable:
        sig = inspect.signature(fn)
        hints = get_type_hints(fn)
        param_docs = _parse_args_doc(inspect.getdoc(fn) or "")
        properties: dict[str, dict] = {}
        required: list[str] = []
        for pname, p in sig.parameters.items():
            ptype = _PY_TO_JSON.get(hints.get(pname), str)
            prop: dict[str, str] = {"type": ptype}
            if pname in param_docs:
                prop["description"] = param_docs[pname]
            properties[pname] = prop
            if p.default is inspect.Parameter.empty:
                required.append(pname)
        TOOLS[fn.__name__] = ToolSpec(
            name=fn.__name__,
            description=description,
            parameters={"type": "object", "properties": properties, "required": required},
            fn=fn,
            param_docs=param_docs,
        )
        return fn

    return deco


def openai_tool_schemas() -> list[dict]:
    """导出 OpenAI Responses API 的 tools 定义（扁平格式）。"""
    return [
        {
            "type": "function",
            "name": spec.name,
            "description": spec.description,
            "parameters": spec.parameters,
        }
        for spec in TOOLS.values()
    ]
