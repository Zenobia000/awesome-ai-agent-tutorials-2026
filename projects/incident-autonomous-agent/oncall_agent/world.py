"""模擬的「線上世界」：4 個服務、日誌、訂單，全部存在一個 SQLite 檔。

讀取：status / logs / query。
寫入：只有 restart()，而且只有固定流程的 execute 節點會呼叫它。
"""

import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

import sqlglot
from sqlglot import exp

from .schemas import RESTARTABLE, RestartArgs

SEED_SERVICES = {
    # service: (state, p95_ms, error_rate)
    "order-api": ("degraded", 1500, 0.12),
    "order-db-proxy": ("degraded", 2300, 0.18),
    "payment-api": ("healthy", 160, 0.001),
    "notification": ("healthy", 100, 0.001),
}
SEED_LOGS = [
    ("order-db-proxy", "14:00 deployment v2; pool exhausted"),
    ("order-db-proxy", "14:01 DB_POOL_TIMEOUT waiting 2000ms"),
    ("order-api", "14:01 upstream order-db-proxy returned 502"),
]
SEED_ORDERS = [
    ("A-101", "failed", "order-api"),
    ("A-102", "failed", "order-api"),
    ("A-103", "paid", "payment-api"),
]
SCHEMA = """
CREATE TABLE IF NOT EXISTS services (
    service TEXT PRIMARY KEY, state TEXT, p95_ms INTEGER, error_rate REAL,
    restart_count INTEGER DEFAULT 0, recover_on_restart INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY, service TEXT, message TEXT
);
CREATE TABLE IF NOT EXISTS orders (
    id TEXT PRIMARY KEY, status TEXT, service TEXT
);
CREATE TABLE IF NOT EXISTS receipts (action_id TEXT PRIMARY KEY, receipt TEXT);
"""


class World:
    def __init__(self, data_dir):
        self.path = Path(data_dir).resolve() / "world.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            if conn.execute("SELECT 1 FROM services").fetchone():
                return
            conn.executemany(
                "INSERT INTO services (service,state,p95_ms,error_rate) "
                "VALUES (?,?,?,?)",
                [(name, *values) for name, values in SEED_SERVICES.items()],
            )
            conn.executemany(
                "INSERT INTO logs (service,message) VALUES (?,?)", SEED_LOGS
            )
            conn.executemany("INSERT INTO orders VALUES (?,?,?)", SEED_ORDERS)

    @contextmanager
    def connect(self):
        """One connection = one transaction (commit or roll back)."""
        conn = sqlite3.connect(self.path, timeout=15)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    # --- reads ----------------------------------------------------------

    def status(self, service):
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM services WHERE service=?", (service,)
            ).fetchone()
        if row is None:
            raise ValueError("未知服務")
        return dict(row)

    def logs(self, service, limit=10):
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT service,message FROM logs WHERE service=? "
                "ORDER BY id DESC LIMIT ?",
                (service, limit),
            )
            return [dict(row) for row in rows]

    def query(self, sql):
        """Text2SQL guard: one SELECT on `orders`, read-only connection."""
        statements = sqlglot.parse(sql, read="sqlite")
        if len(statements) != 1 or not isinstance(statements[0], exp.Select):
            raise ValueError("只接受單一 SELECT")
        if any(t.name != "orders" for t in statements[0].find_all(exp.Table)):
            raise ValueError("只允許查詢 orders")
        # mode=ro: if the checks above miss something, SQLite still
        # refuses every write.
        uri = f"{self.path.as_uri()}?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as conn:
            conn.row_factory = sqlite3.Row
            return [dict(row) for row in conn.execute(sql).fetchmany(100)]

    # --- the only write -------------------------------------------------

    def restart(self, args: RestartArgs):
        """Simulated restart. Idempotent per action_id.

        Receipt and state change share one transaction, so a checkpoint replay
        of the execute node returns the old receipt instead of restarting
        twice.
        """
        if args.service not in RESTARTABLE:
            raise ValueError("服務不在重啟白名單")
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            done = conn.execute(
                "SELECT receipt FROM receipts WHERE action_id=?",
                (args.action_id,),
            ).fetchone()
            if done:
                return json.loads(done[0])
            current = conn.execute(
                "SELECT * FROM services WHERE service=?", (args.service,)
            ).fetchone()
            # Re-check right before acting: an old approval must not restart a
            # service that has already recovered.
            if current["state"] == "healthy":
                raise ValueError("服務已恢復，取消這次重啟")
            after = (
                ("healthy", 90, 0.001)
                if current["recover_on_restart"]
                else ("degraded", 2300, 0.18)
            )
            conn.execute(
                "UPDATE services SET restart_count=restart_count+1, "
                "state=?, p95_ms=?, error_rate=? WHERE service=?",
                (*after, args.service),
            )
            receipt = {
                "action_id": args.action_id,
                "service": args.service,
                "operation": "simulated_restart",
            }
            conn.execute(
                "INSERT INTO receipts VALUES (?,?)",
                (args.action_id, json.dumps(receipt)),
            )
            return receipt
