"""第 1 步：唯讀調查。先收固定的 5 種證據，再交給 diagnoser 寫診斷。

diagnoser 可以是規則（demo）或 LLM agent（live），
但不管是誰，輸出都只是一份 Diagnosis「提案」，沒有任何寫入能力。
"""

ORDER_IMPACT_SQL = (
    "SELECT status, COUNT(*) AS count FROM orders GROUP BY status"
)


def investigate(state, deps):
    service, question = state["service"], state["question"]
    evidence = {
        "metrics": deps.tools.get_metrics(service),
        "logs": deps.tools.search_logs(service),
        "runbooks": deps.tools.search_runbooks(f"{service} {question}"),
        "topology": deps.tools.service_topology(service),
        "orders": deps.tools.query_orders(ORDER_IMPACT_SQL),
    }
    diagnosis = deps.diagnoser.diagnose(state, evidence, deps.recursion_limit)
    return {
        "status": "investigated",
        "evidence": evidence,
        "diagnosis": diagnosis.model_dump(),
        "timeline": [{"step": "investigate", "by": deps.diagnoser.name}],
    }
