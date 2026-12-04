"""把零件組起來，並管理 checkpoint：開始事件、讀取事件、送出人工決定。

thread_id = incident_id：同一個事件的所有步驟都存在同一條 checkpoint 線上，
所以程序重啟後，用事件 ID 就能找回停在審批的那一刻。
"""

from contextlib import ExitStack
from threading import Lock
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from .config import Settings
from .diagnosers import make_diagnoser
from .flow import Deps, build_graph
from .schemas import Decision, IncidentRequest
from .tools import ReadTools, Runbooks, Topology
from .world import World


class ConflictError(ValueError):
    """The incident is not waiting for this decision (HTTP 409)."""


class Runtime:
    def __init__(self, settings: Settings, checkpointer=None, diagnoser=None):
        self.settings = settings
        self.resources = ExitStack()
        self.checkpointer = checkpointer or self._open_checkpointer()
        self.world = World(settings.data_dir)
        self.tools = ReadTools(self.world, Runbooks(settings.mode), Topology())
        self.deps = Deps(
            tools=self.tools,
            world=self.world,
            diagnoser=diagnoser or make_diagnoser(settings),
            recursion_limit=settings.recursion_limit,
        )
        self.graph = build_graph(self.deps, self.checkpointer)
        # Teaching server: one process, decisions handled one at a time.
        self.lock = Lock()

    def _open_checkpointer(self):
        if self.settings.checkpoint == "memory":
            return InMemorySaver()
        if not self.settings.database_url:
            raise ValueError("請設定 ONCALL_DATABASE_URL")
        from langgraph.checkpoint.postgres import PostgresSaver

        saver = self.resources.enter_context(
            PostgresSaver.from_conn_string(self.settings.database_url)
        )
        saver.setup()
        return saver

    def config(self, incident_id):
        return {
            "configurable": {"thread_id": incident_id},
            "recursion_limit": self.settings.recursion_limit,
        }

    def snapshot(self, incident_id):
        state = self.graph.get_state(self.config(incident_id))
        if not state.values:
            raise KeyError("找不到事件")
        pending = [i.value for task in state.tasks for i in task.interrupts]
        return {**state.values, "pending": pending}

    def stream_new(self, request: IncidentRequest):
        """Yield events: incident → step (one per finished node) → state."""
        incident_id = str(uuid4())
        with self.lock:
            yield {"event": "incident", "data": {"incident_id": incident_id}}
            updates = self.graph.stream(
                {"incident_id": incident_id, **request.model_dump()},
                self.config(incident_id),
                stream_mode="updates",
            )
            for update in updates:
                for step, values in update.items():
                    if step != "__interrupt__":
                        values = values or {}
                        yield {
                            "event": "step",
                            "data": {
                                "step": step,
                                "status": values.get("status"),
                                "timeline": values.get("timeline", []),
                            },
                        }
            yield {"event": "state", "data": self.snapshot(incident_id)}

    def start(self, request: IncidentRequest):
        events = list(self.stream_new(request))
        return events[-1]["data"]

    def decide(self, incident_id, decision: Decision):
        with self.lock:
            state = self.snapshot(incident_id)
            if state["status"] != "awaiting_approval" or not state["pending"]:
                raise ConflictError("事件目前沒有待審操作")
            if decision.action_id != state["proposal"]["action_id"]:
                raise ConflictError("操作識別碼不符")
            self.graph.invoke(
                Command(resume=decision.model_dump()), self.config(incident_id)
            )
            return self.snapshot(incident_id)

    def close(self):
        self.resources.close()
