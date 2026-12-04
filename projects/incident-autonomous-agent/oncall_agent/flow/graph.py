"""先讀這個檔：整個專案唯一的寫入路徑。

    investigate → plan → approve → execute → verify

每一關都有一條提早結束的出口；只有前一關給出指定狀態，才能進下一關。
"""

from functools import partial

from langgraph.graph import END, START, StateGraph

from .approve import approve
from .execute import execute
from .investigate import investigate
from .plan import plan
from .state import Deps, IncidentInput, IncidentState
from .verify import verify

STEPS = [
    ("investigate", investigate),
    ("plan", plan),
    ("approve", approve),
    ("execute", execute),
    ("verify", verify),
]


def go_if(status, next_step):
    """Continue to next_step only when the state has the given status."""
    return lambda state: next_step if state["status"] == status else END


def build_graph(deps: Deps, checkpointer):
    graph = StateGraph(IncidentState, input_schema=IncidentInput)
    for name, node in STEPS:
        graph.add_node(name, partial(node, deps=deps))

    graph.add_edge(START, "investigate")
    graph.add_edge("investigate", "plan")
    graph.add_conditional_edges("plan", go_if("awaiting_approval", "approve"))
    graph.add_conditional_edges("approve", go_if("approved", "execute"))
    graph.add_conditional_edges("execute", go_if("executed", "verify"))
    graph.add_edge("verify", END)
    return graph.compile(checkpointer=checkpointer)
