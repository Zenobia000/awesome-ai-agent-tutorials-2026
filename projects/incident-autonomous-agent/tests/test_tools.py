"""唯讀工具：SQL 邊界、混合檢索與降級、依賴圖、真正的 MCP 往返。"""

import asyncio
import sqlite3

import pytest
from sqlglot.errors import ParseError

from oncall_agent.tools import Runbooks


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM orders",
        "SELECT * FROM orders; DELETE FROM orders",
        "PRAGMA table_info(orders)",
        "SELECT * FROM services",
        "SELECT * FROM sqlite_master",
        "SELECT load_extension('/tmp/unsafe')",
        "WITH x AS (SELECT * FROM services) SELECT * FROM x",
    ],
)
def test_sql_rejects_writes_and_other_tables(runtime, sql):
    with pytest.raises((ValueError, sqlite3.DatabaseError, ParseError)):
        runtime.tools.query_orders(sql)
    assert len(runtime.tools.query_orders("SELECT * FROM orders")) == 3


def test_sql_counts_orders(runtime):
    rows = runtime.tools.query_orders(
        "SELECT status, COUNT(*) AS count FROM orders GROUP BY status"
    )
    assert {r["status"]: r["count"] for r in rows} == {"failed": 2, "paid": 1}


def test_hybrid_retrieval_then_bm25_fallback():
    runbooks = Runbooks("demo")
    result = runbooks.search("order-db-proxy DB_POOL_TIMEOUT pool exhausted")
    assert result["method"] == "dense+bm25+rrf"
    assert result["hits"][0]["source"] == "db-pool.md"

    def offline(texts):
        raise ConnectionError("embedding service down")

    runbooks.embed, runbooks.doc_vectors = offline, None
    fallback = runbooks.search("DB_POOL_TIMEOUT")
    assert fallback["method"] == "bm25-fallback"
    assert fallback["hits"][0]["source"] == "db-pool.md"


def test_topology_walks_dependencies(runtime):
    result = runtime.tools.service_topology("order-api")
    assert result["depends_on"] == ["order-db-proxy", "payment-api"]
    assert result["used_by"] == ["notification"]


def test_mcp_server_lists_only_read_tools_and_answers(runtime):
    from oncall_agent.diagnosers.mcp_tools import mcp_tools

    calls = []

    async def round_trip():
        async with mcp_tools(runtime.settings, calls) as tools:
            by_name = {tool.name: tool for tool in tools}
            metrics = await by_name["get_metrics"].ainvoke(
                {"args": {"service": "order-db-proxy"}}
            )
            bad = await by_name["get_metrics"].ainvoke(
                {"args": {"service": "not-a-service"}}
            )
            return by_name, metrics, bad

    tools, metrics, bad = asyncio.run(round_trip())
    assert set(tools) == {
        "get_metrics",
        "search_logs",
        "query_orders",
        "search_runbooks",
        "service_topology",
    }
    assert all(tool.args_schema["type"] == "object" for tool in tools.values())
    assert '"degraded"' in metrics
    assert "error" in bad.lower() or "valid" in bad.lower()
    assert calls == ["get_metrics", "get_metrics"]
