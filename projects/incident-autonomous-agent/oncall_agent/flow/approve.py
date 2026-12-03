"""第 3 步：interrupt() 暫停整張圖，等人核准或拒絕。

這個節點沒有任何副作用。恢復時 LangGraph 會從頭重跑這個節點，
所以副作用（重啟）必須放在下一個節點 execute。
"""

from langgraph.types import interrupt

from ..schemas import Decision


def approve(state, deps):
    answer = interrupt(
        {
            "type": "restart_approval",
            "proposal": state["proposal"],
            "summary": state["diagnosis"]["summary"],
            "consequence": "只會重啟教學模擬服務（SQLite），不碰真實系統。",
        }
    )
    decision = Decision.model_validate(answer)
    if decision.action_id != state["proposal"]["action_id"]:
        raise ValueError("審批與操作識別碼不符")
    return {
        "status": "approved" if decision.approved else "denied",
        "decision": decision.model_dump(),
        "timeline": [
            {
                "step": "approve",
                "by": decision.reviewer,
                "approved": decision.approved,
            }
        ],
    }
