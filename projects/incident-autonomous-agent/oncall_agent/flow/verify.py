"""第 5 步：重新讀指標，三個條件全部成立才算修好。

讀不到指標也算失敗：「無法確認」不能被回報成「成功」。
"""


def verify(state, deps):
    try:
        after = deps.tools.get_metrics(state["service"])
        passed = (
            after["state"] == "healthy"
            and after["p95_ms"] < 1000
            and after["error_rate"] < 0.05
        )
        verification = {
            "passed": passed,
            "before": state["evidence"]["metrics"],
            "after": after,
        }
    except Exception as exc:
        passed = False
        verification = {"passed": False, "error": type(exc).__name__}
    return {
        "status": "verified" if passed else "verification_failed",
        "verification": verification,
        "timeline": [{"step": "verify", "passed": passed}],
    }
