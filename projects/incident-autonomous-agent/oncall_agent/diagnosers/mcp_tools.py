"""MCP → function calling 的橋：連上 mcp_server.py，把它列出的工具交給模型。

1. stdio 啟動 server，建立一個 session（整個調查共用這一個子程序）
2. list_tools()：工具名稱、說明、JSON schema 全由 server 提供
3. 每個工具包成 LangChain StructuredTool：模型用 function calling 選工具，
   真正的呼叫透過 session.call_tool() 送回 server

註：langchain-mcp-adapters 目前只支援 mcp<2，本課使用 mcp 2.x，所以自己接。
"""

import json
import os
import sys
from contextlib import asynccontextmanager

from langchain_core.tools import StructuredTool, ToolException
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from ..config import ROOT


@asynccontextmanager
async def mcp_tools(settings, calls=None):
    """Yield the server's tools; if `calls` is a list, log each tool name."""
    server = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / "mcp_server.py")],
        env={
            **os.environ,
            "ONCALL_DATA_DIR": settings.data_dir,
            "ONCALL_MODE": settings.mode,
            "PYTHONPATH": str(ROOT),
        },
    )
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listed = await session.list_tools()
            yield [
                as_langchain_tool(session, tool, calls)
                for tool in listed.tools
            ]


def as_langchain_tool(session, tool, calls=None):
    async def call(**arguments):
        if calls is not None:
            calls.append(tool.name)
        result = await session.call_tool(tool.name, arguments)
        text = "".join(c.text for c in result.content if c.type == "text")
        if result.is_error:
            raise ToolException(text or "MCP 工具呼叫失敗")
        if result.structured_content is not None:
            return json.dumps(result.structured_content, ensure_ascii=False)
        return text

    return StructuredTool(
        name=tool.name,
        description=tool.description or tool.name,
        args_schema=tool.input_schema,  # JSON schema straight from the server
        coroutine=call,
        handle_tool_error=True,  # let the model see the error and retry
    )
