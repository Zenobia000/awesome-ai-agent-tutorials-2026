"""誰來寫診斷：這是整個流程裡唯一可以替換的部分。

兩者都實作 diagnose(state, evidence, recursion_limit) -> Diagnosis。
"""

from .rules import RuleDiagnoser


def make_diagnoser(settings):
    if settings.mode == "live":
        from .agent import AgentDiagnoser  # heavy imports only when needed

        return AgentDiagnoser(settings)
    return RuleDiagnoser()


__all__ = ["RuleDiagnoser", "make_diagnoser"]
