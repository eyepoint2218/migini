from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo


class DB:
    def __init__(self, path: str = "app_data.sqlite"):
        self.path = path
        self._init()

    def conn(self):
        return sqlite3.connect(self.path)

    def _init(self):
        with self.conn() as con:
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT,
                    rule_version TEXT,
                    file_name TEXT,
                    total_rows INTEGER,
                    queue_count INTEGER
                )
                """
            )
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS queue_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER,
                    row_idx INTEGER,
                    field_name TEXT,
                    reason TEXT,
                    raw_value TEXT,
                    cleaned_value TEXT,
                    candidates TEXT,
                    fail_reason TEXT,
                    recommended_value TEXT,
                    status TEXT DEFAULT 'OPEN',
                    chosen_value TEXT,
                    resolved_at TEXT
                )
                """
            )
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER,
                    row_idx INTEGER,
                    field_name TEXT,
                    rule_id TEXT,
                    raw_value TEXT,
                    cleaned_value TEXT,
                    out TEXT,
                    score REAL
                )
                """
            )

    def insert_run(self, rule_version: str, file_name: str, total_rows: int, queue_count: int) -> int:
        now = datetime.now(ZoneInfo("Asia/Seoul")).isoformat()
        with self.conn() as con:
            cur = con.execute(
                "INSERT INTO runs(created_at, rule_version, file_name, total_rows, queue_count) VALUES (?, ?, ?, ?, ?)",
                (now, rule_version, file_name, total_rows, queue_count),
            )
            return int(cur.lastrowid)

    def insert_queue_items(self, run_id: int, items: list[dict]):
        with self.conn() as con:
            con.executemany(
                """
                INSERT INTO queue_items(run_id, row_idx, field_name, reason, raw_value, cleaned_value, candidates, fail_reason, recommended_value, status)
                VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN')
                """,
                [
                    (
                        run_id,
                        i["row_idx"],
                        i["field_name"],
                        i["reason"],
                        i["raw_value"],
                        i["cleaned_value"],
                        json.dumps(i["candidates"], ensure_ascii=False),
                        i.get("fail_reason"),
                        i.get("recommended_value"),
                    )
                    for i in items
                ],
            )

    def insert_audit_logs(self, run_id: int, logs: list[dict]):
        with self.conn() as con:
            con.executemany(
                "INSERT INTO audit_logs(run_id, row_idx, field_name, rule_id, raw_value, cleaned_value, out, score) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [(run_id, l["row_idx"], l["field"], l["rule_id"], l["raw"], l["cleaned"], l["out"], l["score"]) for l in logs],
            )

    def list_queue(self, status: str | None = None, reason: str | None = None):
        query = "SELECT id, run_id, row_idx, field_name, reason, raw_value, cleaned_value, candidates, fail_reason, recommended_value, status, chosen_value FROM queue_items WHERE 1=1"
        params = []
        if status and status != "ALL":
            query += " AND status=?"
            params.append(status)
        if reason and reason != "ALL":
            query += " AND reason=?"
            params.append(reason)
        with self.conn() as con:
            rows = con.execute(query + " ORDER BY id DESC", params).fetchall()
        keys = ["id", "run_id", "row_idx", "field_name", "reason", "raw_value", "cleaned_value", "candidates", "fail_reason", "recommended_value", "status", "chosen_value"]
        out = []
        for r in rows:
            d = dict(zip(keys, r))
            d["candidates"] = json.loads(d["candidates"] or "[]")
            out.append(d)
        return out

    def resolve_queue_item(self, item_id: int, chosen_value: str):
        now = datetime.now(ZoneInfo("Asia/Seoul")).isoformat()
        with self.conn() as con:
            con.execute(
                "UPDATE queue_items SET status='RESOLVED', chosen_value=?, resolved_at=? WHERE id=?",
                (chosen_value, now, item_id),
            )

    def list_runs(self):
        with self.conn() as con:
            rows = con.execute("SELECT id, created_at, rule_version, file_name, total_rows, queue_count FROM runs ORDER BY id DESC").fetchall()
        return rows

    def sample_audit(self, run_id: int, limit: int = 20):
        with self.conn() as con:
            rows = con.execute(
                "SELECT row_idx, field_name, rule_id, raw_value, cleaned_value, out, score FROM audit_logs WHERE run_id=? ORDER BY id DESC LIMIT ?",
                (run_id, limit),
            ).fetchall()
        return rows
