"""所有邊界的資料形狀：HTTP 輸入、工具參數、模型輸出、人工決定。

每個類別都設 extra="forbid"：多一個欄位就拒絕，不猜測。
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool

Service = Literal["order-api", "order-db-proxy", "payment-api", "notification"]

# The only services the flow may restart; everything else goes to a human.
RESTARTABLE = frozenset({"order-db-proxy", "notification"})


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- HTTP input ---------------------------------------------------------


class IncidentRequest(Strict):
    service: Service = "order-db-proxy"
    question: str = Field(
        default="下單持續 502，請調查原因。", min_length=1, max_length=2000
    )


# --- Read-only tool arguments -------------------------------------------


class ServiceArgs(Strict):
    service: Service


class LogArgs(ServiceArgs):
    limit: int = Field(default=10, ge=1, le=50)


class SearchArgs(Strict):
    query: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=3, ge=1, le=10)


class SQLArgs(Strict):
    sql: str = Field(min_length=1, max_length=2000)


# --- What the diagnoser (rules or LLM) must hand back --------------------


class Diagnosis(Strict):
    summary: str = Field(min_length=1, max_length=4000)
    evidence: list[str] = Field(min_length=1, max_length=12)
    action: Literal["restart", "none"]
    target: Service
    rationale: str = Field(min_length=1, max_length=2000)


# --- The single write and the human decision that unlocks it -------------


class RestartArgs(ServiceArgs):
    action_id: str = Field(min_length=1, max_length=64)


class Decision(Strict):
    action_id: str = Field(min_length=1, max_length=64)
    approved: StrictBool  # "yes" or "true" strings are rejected
    reviewer: str = Field(min_length=1, max_length=100)
    comment: str = Field(default="", max_length=1000)
