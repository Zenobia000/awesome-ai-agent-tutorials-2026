"""固定流程 investigate → plan → approve → execute → verify。

從 graph.py 讀起。
"""

from .graph import build_graph
from .state import Deps

__all__ = ["Deps", "build_graph"]
