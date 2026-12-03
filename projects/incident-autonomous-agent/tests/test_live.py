"""可選整合測試：真正的模型（Ollama）透過 MCP 調查，再走同一條審批流程。"""

import os

import pytest
from conftest import approval, restarts

from oncall_agent.config import Settings
from oncall_agent.runtime import Runtime
from oncall_agent.schemas import IncidentRequest


@pytest.mark.skipif(
    os.getenv("ONCALL_TEST_LIVE") != "1",
    reason="需 Ollama 的 qwen2.5:3b 與 bge-m3；設定 ONCALL_TEST_LIVE=1",
)
def test_real_agent_investigates_then_waits_for_human(tmp_path):
    runtime = Runtime(Settings(mode="live", data_dir=str(tmp_path)))
    try:
        state = runtime.start(IncidentRequest())
        assert state["timeline"][0]["by"] == "deep-agent"
        assert state["evidence"]["runbooks"]["method"] == "dense+bm25+rrf"
        assert restarts(runtime) == 0
        if state["status"] == "awaiting_approval":
            result = runtime.decide(state["incident_id"], approval(state))
            assert result["status"] == "verified"
    finally:
        runtime.close()
