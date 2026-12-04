"""第 2 步：用程式（不是模型）檢查診斷，決定要不要提出重啟。

三道關卡，任何一道沒過就提早結束，不會走到審批：
1. 診斷的目標服務必須是正在調查的服務 → 否則 blocked
2. 服務必須在重啟白名單 → 否則 manual_review（交給人）
3. 服務確實不健康、診斷也建議重啟 → 否則 resolved
"""

from ..schemas import RESTARTABLE, Diagnosis, RestartArgs


def plan(state, deps):
    diagnosis = Diagnosis.model_validate(state["diagnosis"])
    service = state["service"]
    healthy = state["evidence"]["metrics"]["state"] == "healthy"

    if diagnosis.target != service:
        result = {"status": "blocked", "error": "建議目標與調查服務不符"}
    elif service not in RESTARTABLE:
        result = {"status": "manual_review", "error": "服務不在重啟白名單"}
    elif diagnosis.action == "none" or healthy:
        result = {"status": "resolved"}
    else:
        proposal = RestartArgs(service=service, action_id=state["incident_id"])
        result = {
            "status": "awaiting_approval",
            "proposal": proposal.model_dump(),
        }
    return {
        **result,
        "timeline": [{"step": "plan", "outcome": result["status"]}],
    }
