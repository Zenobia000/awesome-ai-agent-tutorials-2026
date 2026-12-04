"""demo 模式的診斷者：幾行固定規則，不需要模型。

它和 agent.py 交出同一種結果：(Diagnosis, 呼叫過的工具)，
所以後面的流程完全一樣。
規則只讀流程收好的證據，自己不呼叫工具，所以工具清單是空的。
"""

from ..schemas import RESTARTABLE, Diagnosis


class RuleDiagnoser:
    name = "rules"

    def diagnose(self, state, evidence, recursion_limit):
        service = state["service"]
        metrics = evidence["metrics"]
        unhealthy = metrics["state"] != "healthy"
        action = "restart" if unhealthy and service in RESTARTABLE else "none"
        facts = [
            f"指標：{metrics['state']}，p95={metrics['p95_ms']}ms，"
            f"error_rate={metrics['error_rate']}",
            *[f"日誌：{row['message']}" for row in evidence["logs"]],
            *[
                f"手冊：{hit['source']}"
                for hit in evidence["runbooks"]["hits"]
            ],
        ]
        if evidence["topology"]["depends_on"]:
            facts.append(
                "依賴：" + "、".join(evidence["topology"]["depends_on"])
            )
        diagnosis = Diagnosis(
            summary=(
                f"{service} 已降級，需要處理。"
                if unhealthy
                else f"{service} 目前健康，不需重啟。"
            ),
            evidence=facts[:12],
            action=action,
            target=service,
            rationale="依 runbook 的固定規則提出建議；是否執行由人決定。",
        )
        return diagnosis, []
