"""把 oncall_agent.tools 的 5 個唯讀工具包成 stdio MCP server。

live 模式的 agent 不在程式裡寫工具清單，而是連上這個 server、
用 list_tools 拿到工具與 schema。stdout 只給 MCP 協定使用，不要 print。

單獨啟動檢查：python mcp_server.py（需 PYTHONPATH 指向本專案）
"""

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from oncall_agent.config import Settings
from oncall_agent.schemas import LogArgs, SearchArgs, ServiceArgs, SQLArgs
from oncall_agent.tools import ReadTools, Runbooks, Topology
from oncall_agent.world import World

settings = Settings.from_env()
tools = ReadTools(
    World(settings.data_dir), Runbooks(settings.mode), Topology()
)
server = MCPServer("oncall-readonly", version="2.0.0")
READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)


@server.tool(annotations=READ_ONLY)
def get_metrics(args: ServiceArgs) -> dict:
    """讀取服務健康狀態、p95 延遲與錯誤率。"""
    return tools.get_metrics(args.service)


@server.tool(annotations=READ_ONLY)
def search_logs(args: LogArgs) -> list[dict]:
    """讀取服務最近的日誌。"""
    return tools.search_logs(args.service, args.limit)


@server.tool(annotations=READ_ONLY)
def query_orders(args: SQLArgs) -> list[dict]:
    """唯讀查詢 orders(id, status, service)；單一 SELECT，上限 100 筆。"""
    return tools.query_orders(args.sql)


@server.tool(annotations=READ_ONLY)
def search_runbooks(args: SearchArgs) -> dict:
    """Dense + BM25 + RRF 混合檢索操作手冊。"""
    return tools.search_runbooks(args.query, args.limit)


@server.tool(annotations=READ_ONLY)
def service_topology(args: ServiceArgs) -> dict:
    """查詢服務的上下游依賴（depends_on / used_by）。"""
    return tools.service_topology(args.service)


if __name__ == "__main__":
    server.run(transport="stdio")
