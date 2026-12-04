"""可選整合測試：真正的模型透過 MCP 調查，再走同一條審批流程。

模型端點照課程慣例：有 CLOUD_API_KEY 走雲端 API，否則走本機 Ollama。
"""

import os

import pytest
from conftest import approval, restarts

from oncall_agent.config import Settings
from oncall_agent.runtime import Runtime
from oncall_agent.schemas import IncidentRequest


@pytest.mark.skipif(
    os.getenv("ONCALL_TEST_LIVE") != "1",
    reason="需要模型端點（CLOUD_API_KEY 或 Ollama）；設定 ONCALL_TEST_LIVE=1",
)
def test_real_agent_investigates_then_waits_for_human(tmp_path):
    runtime = Runtime(Settings(mode="live", data_dir=str(tmp_path)))
    try:
        state = runtime.start(IncidentRequest())
        first = state["timeline"][0]
        assert first["by"] == "deep-agent"
        # The agent gets no pre-collected evidence, so it must use MCP.
        assert first["tool_calls"], "agent 沒有呼叫任何 MCP 工具"
        # Embeddings stay local in this course; API-only runs fall back.
        assert state["evidence"]["runbooks"]["method"] in {
            "dense+bm25+rrf",
            "bm25-fallback",
        }
        assert restarts(runtime) == 0
        if state["status"] == "awaiting_approval":
            result = runtime.decide(state["incident_id"], approval(state))
            assert result["status"] == "verified"
    finally:
        runtime.close()
