"""設定 ONCALL_TEST_POSTGRES 才執行：關掉 runtime 後從 PostgreSQL 續審。"""

import os

import pytest
from conftest import approval

from oncall_agent.config import Settings
from oncall_agent.runtime import Runtime
from oncall_agent.schemas import IncidentRequest


@pytest.mark.skipif(
    not os.getenv("ONCALL_TEST_POSTGRES"),
    reason="需要隔離 PostgreSQL 測試資料庫",
)
def test_postgres_survives_closed_runtime(tmp_path):
    settings = Settings(
        data_dir=str(tmp_path),
        checkpoint="postgres",
        database_url=os.environ["ONCALL_TEST_POSTGRES"],
    )
    first = Runtime(settings)
    state = first.start(IncidentRequest())
    first.close()
    second = Runtime(settings)
    try:
        restored = second.snapshot(state["incident_id"])
        assert restored["status"] == "awaiting_approval"
        result = second.decide(state["incident_id"], approval(restored))
        assert result["status"] == "verified"
    finally:
        second.close()
