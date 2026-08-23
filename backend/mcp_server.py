"""MCP Server：把 SellerPilot 的业务工具暴露给 Claude Desktop / Cursor 等通用客户端。

与 Agent 循环共用同一份工具注册表（app/agent/tools），一处实现、两个宿主。

用法：
  stdio（Claude Desktop）：uv run mcp_server.py
  SSE（Cursor / 远程）：  uv run mcp_server.py --sse --port 9700
"""

import sys

from mcp.server.mcpserver.server import MCPServer

from app.agent.tools import definitions  # noqa: F401  触发工具注册
from app.agent.tools.registry import TOOLS

server = MCPServer(
    name="sellerpilot",
    description="SellerPilot（卖家领航）Amazon 运营工作台：销量/库存/订单查询与知识库检索",
)

for spec in TOOLS.values():
    server.add_tool(spec.fn, name=spec.name, description=spec.description)

if __name__ == "__main__":
    if "--sse" in sys.argv:
        port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9700
        server.run(transport="sse", host="0.0.0.0", port=port)
    else:
        server.run(transport="stdio")
