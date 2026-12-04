"""服務依賴圖（M4 的 GraphRAG 概念）：用 networkx 沿依賴邊找根因候選。

order-api 回 502 時，真正壞掉的常是它依賴的下游服務；
沿著 DEPENDS_ON 邊往下走，就能把下游服務列為候選。
"""

import json

import networkx as nx

from ..config import ROOT


class Topology:
    def __init__(self):
        edges = json.loads((ROOT / "data/topology.json").read_text())
        # Edge a -> b means "a depends on b".
        self.graph = nx.DiGraph(edges)

    def lookup(self, service):
        if service not in self.graph:
            return {"service": service, "depends_on": [], "used_by": []}
        return {
            "service": service,
            "depends_on": sorted(nx.descendants(self.graph, service)),
            "used_by": sorted(nx.ancestors(self.graph, service)),
        }
