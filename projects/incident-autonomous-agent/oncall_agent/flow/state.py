"""流程共用的兩樣東西：狀態（會被 checkpoint 存下來）與依賴（不會）。"""

import operator
from dataclasses import dataclass
from typing import Annotated, Any, Literal, TypedDict

Status = Literal[
    "investigated",
    "awaiting_approval",  # paused at interrupt(), waiting for a human
    "resolved",  # healthy or nothing to do
    "manual_review",  # service not on the restart allowlist
    "blocked",  # diagnosis targets a different service
    "approved",
    "denied",
    "executed",
    "execution_failed",
    "verified",
    "verification_failed",
]


class IncidentInput(TypedDict):
    incident_id: str
    service: str
    question: str


class IncidentState(IncidentInput, total=False):
    status: Status
    evidence: dict
    diagnosis: dict
    proposal: dict
    decision: dict
    receipt: dict
    verification: dict
    error: str
    # Reducer: each node returns only its own entry; LangGraph appends it.
    timeline: Annotated[list[dict], operator.add]


@dataclass
class Deps:
    """Live objects the nodes use. Never stored in a checkpoint."""

    tools: Any  # oncall_agent.tools.ReadTools
    world: Any  # oncall_agent.world.World — only execute.py writes to it
    diagnoser: Any  # oncall_agent.diagnosers.*
    recursion_limit: int = 40
