"""冒烟测试：RAG 分块、工具 schema 生成、密码与 token 逻辑（不依赖外部服务）。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent.tools.definitions import query_low_stock  # noqa: E402
from app.agent.tools.registry import TOOLS, openai_tool_schemas  # noqa: E402
from app.core.security import hash_password, verify_password  # noqa: E402
from app.services.kb import split_text  # noqa: E402


def test_split_text_basic():
    chunks = split_text("字" * 1200)
    assert len(chunks) == 3  # 1200 字，步长 450：0-500 / 450-950 / 900-1200
    assert len(chunks[0]) == 500
    # 相邻块存在重叠
    assert chunks[0][-50:] == chunks[1][:50]


def test_split_text_short():
    assert split_text("短文本") == ["短文本"]
    assert split_text("   ") == []


def test_tool_registry_schema():
    schemas = {t["name"]: t for t in openai_tool_schemas()}
    assert set(TOOLS) == set(schemas)
    low = schemas["query_low_stock"]
    assert low["type"] == "function"
    assert low["parameters"]["properties"]["site"]["type"] == "string"
    assert low["parameters"]["properties"]["site"]["description"]  # docstring Args 已注入
    assert low["parameters"]["required"] == []


def test_tool_runs_against_db():
    # 需要数据库与种子数据；无数据时应返回空列表而非报错
    result = query_low_stock(site="ZZ")  # 不存在的站点
    assert result == {"count": 0, "low_stock": []}


def test_password_hash():
    h = hash_password("admin123")
    assert h != "admin123"
    assert verify_password("admin123", h)
    assert not verify_password("wrong", h)
    assert not verify_password("admin123", "not-a-hash")
