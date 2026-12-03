"""5 個唯讀工具的唯一定義。

誰會呼叫它們：
- flow/investigate.py：固定流程先收一輪基本證據。
- mcp_server.py：把同一組工具包成 MCP server，給 live 模式的 agent 用。

這裡沒有任何寫入工具；重啟不在 agent 能拿到的工具清單裡。
"""

from ..schemas import LogArgs, SearchArgs, ServiceArgs, SQLArgs
from .runbooks import Runbooks
from .topology import Topology


class ReadTools:
    def __init__(self, world, runbooks: Runbooks, topology: Topology):
        self.world = world
        self.runbooks = runbooks
        self.topology = topology

    # Each tool validates its arguments with a Pydantic model first.

    def get_metrics(self, service):
        args = ServiceArgs(service=service)
        return self.world.status(args.service)

    def search_logs(self, service, limit=10):
        args = LogArgs(service=service, limit=limit)
        return self.world.logs(args.service, args.limit)

    def query_orders(self, sql):
        args = SQLArgs(sql=sql)
        return self.world.query(args.sql)

    def search_runbooks(self, query, limit=3):
        args = SearchArgs(query=query, limit=limit)
        return self.runbooks.search(args.query, args.limit)

    def service_topology(self, service):
        args = ServiceArgs(service=service)
        return self.topology.lookup(args.service)
