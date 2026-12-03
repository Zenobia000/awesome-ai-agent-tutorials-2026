"""第 4 步：整個系統唯一的寫入點。

只有走到這裡才會呼叫 world.restart()；而這裡只能從 approve 的
「approved」分支走進來。回報以 world 給的收據為準，不以模型說的為準。
"""

from ..schemas import Decision, RestartArgs


def execute(state, deps):
    decision = Decision.model_validate(state["decision"])
    proposal = RestartArgs.model_validate(state["proposal"])
    if not decision.approved or decision.action_id != proposal.action_id:
        raise ValueError("缺少有效人工核准")
    try:
        receipt = deps.world.restart(proposal)
    except ValueError as exc:
        return {
            "status": "execution_failed",
            "error": str(exc),
            "timeline": [{"step": "execute", "ok": False}],
        }
    return {
        "status": "executed",
        "receipt": receipt,
        "timeline": [{"step": "execute", "ok": True}],
    }
