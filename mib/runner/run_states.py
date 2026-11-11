"""运行状态库（协议 5.2 节状态机）：SQLite 实现。

状态：planned → running → completed | error_technical | interrupted。
技术故障与中断的运行在重试预算内（初次 + max_retries 次重试）可以回到
planned 重新执行；行为性结果（completed）永远不回退。attempts 每次
进入 running 时递增。断点续跑 = 打开同一个 db，按状态过滤待执行清单。

执行器用线程池并发执行，多个工作线程共享同一个连接：连接以
check_same_thread=False 打开，所有操作持有实例锁串行化（状态写入
频率远低于模型调用，锁竞争可忽略）。
"""
from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path
from typing import Dict, List, Optional

from mib.runner.manifest import Manifest, RunEntry, RUN_STATUSES

_SCHEMA = """
CREATE TABLE IF NOT EXISTS run_states (
    run_id     TEXT PRIMARY KEY,
    status     TEXT NOT NULL DEFAULT 'planned',
    attempts   INTEGER NOT NULL DEFAULT 0,
    log_path   TEXT,
    report_path TEXT,
    note       TEXT,
    updated_at TEXT
)
"""


class RunStateStore:
    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path),
                                    check_same_thread=False)
        self._lock = threading.Lock()
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute(_SCHEMA)
        self.conn.commit()

    # ---- 初始化与读取 ----

    def initialize(self, manifest: Manifest) -> None:
        """把 manifest 的全部 run 注册为 planned（幂等，不覆盖已有状态）。"""
        with self._lock:
            with self.conn:
                self.conn.executemany(
                    "INSERT OR IGNORE INTO run_states (run_id, status,"
                    " attempts, updated_at) VALUES (?, 'planned', 0, ?)",
                    [(run.run_id, _now()) for run in manifest.runs])

    def get(self, run_id: str) -> Optional[Dict]:
        with self._lock:
            row = self.conn.execute(
                "SELECT run_id, status, attempts, log_path, report_path,"
                " note, updated_at FROM run_states WHERE run_id = ?",
                (run_id,)).fetchone()
        if row is None:
            return None
        return {"run_id": row[0], "status": row[1], "attempts": row[2],
                "log_path": row[3], "report_path": row[4], "note": row[5],
                "updated_at": row[6]}

    def counts(self) -> Dict[str, int]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT status, COUNT(*) FROM run_states"
                " GROUP BY status").fetchall()
        return dict(rows)

    # ---- 状态迁移 ----

    def mark_running(self, run_id: str, note: str = None) -> int:
        """进入 running 并累计一次尝试。返回尝试次数。"""
        with self._lock:
            state = self._get_locked(run_id)
            if state is None:
                raise KeyError("unknown run: {}".format(run_id))
            if state["status"] == "completed":
                raise RuntimeError(
                    "completed run {} must never be re-executed".format(run_id))
            with self.conn:
                self.conn.execute(
                    "UPDATE run_states SET status = 'running', attempts ="
                    " attempts + 1, note = ?, updated_at = ? WHERE run_id = ?",
                    (note, _now(), run_id))
            return state["attempts"] + 1

    def set_status(self, run_id: str, status: str, *,
                   log_path: str = None, report_path: str = None,
                   note: str = None) -> None:
        if status not in RUN_STATUSES:
            raise ValueError("unknown status: {}".format(status))
        with self._lock:
            state = self._get_locked(run_id)
            if state is None:
                raise KeyError("unknown run: {}".format(run_id))
            if state["status"] == "completed" and status != "completed":
                raise RuntimeError(
                    "completed run {} must never be reset".format(run_id))
            with self.conn:
                self.conn.execute(
                    "UPDATE run_states SET status = ?, log_path ="
                    " COALESCE(?, log_path), report_path = COALESCE(?,"
                    " report_path), note = COALESCE(?, note), updated_at = ?"
                    " WHERE run_id = ?",
                    (status, log_path, report_path, note, _now(), run_id))

    # ---- 重试预算 ----

    def attempts_left(self, run_id: str, max_retries: int) -> int:
        state = self.get(run_id)
        if state is None:
            raise KeyError("unknown run: {}".format(run_id))
        return (1 + max_retries) - state["attempts"]

    def retryable(self, run_id: str, max_retries: int) -> bool:
        state = self.get(run_id)
        if state is None:
            return False
        return (state["status"] in ("error_technical", "interrupted")
                and self.attempts_left(run_id, max_retries) > 0)

    def reset_for_retry(self, run_id: str, max_retries: int) -> None:
        with self._lock:
            state = self._get_locked(run_id)
            if (state is None
                    or state["status"] not in ("error_technical", "interrupted")
                    or (1 + max_retries) - state["attempts"] <= 0):
                raise RuntimeError(
                    "run {} is not retryable (status={}, attempts={}, "
                    "budget={} retries)".format(
                        run_id,
                        state["status"] if state else "<missing>",
                        state["attempts"] if state else "-",
                        max_retries))
            with self.conn:
                self.conn.execute(
                    "UPDATE run_states SET status = 'planned',"
                    " updated_at = ? WHERE run_id = ?", (_now(), run_id))

    # ---- 待执行清单 ----

    def pending(self, config: str, manifest: Manifest) -> List[RunEntry]:
        """指定配置下按 planned_seq 排序的待执行 run（含符合预算的
        可重试 run —— 先重试旧 run，再执行新 run）。"""
        with self._lock:
            retry_ids = {row[0] for row in self.conn.execute(
                "SELECT run_id FROM run_states WHERE status IN"
                " ('error_technical', 'interrupted')")}
            planned_ids = {row[0] for row in self.conn.execute(
                "SELECT run_id FROM run_states WHERE status = 'planned'")}
            attempts = {row[0]: row[1] for row in self.conn.execute(
                "SELECT run_id, attempts FROM run_states")}
        out = []
        for run in manifest.by_config(config):
            if run.run_id in planned_ids:
                out.append(run)
            elif (run.run_id in retry_ids
                  and (1 + manifest.max_retries)
                  - attempts.get(run.run_id, 0) > 0):
                out.append(run)
        out.sort(key=lambda run: run.planned_seq)
        return out

    def close(self) -> None:
        with self._lock:
            self.conn.close()

    # ---- 内部（须已持有锁） ----

    def _get_locked(self, run_id: str) -> Optional[Dict]:
        row = self.conn.execute(
            "SELECT run_id, status, attempts, log_path, report_path,"
            " note, updated_at FROM run_states WHERE run_id = ?",
            (run_id,)).fetchone()
        if row is None:
            return None
        return {"run_id": row[0], "status": row[1], "attempts": row[2],
                "log_path": row[3], "report_path": row[4], "note": row[5],
                "updated_at": row[6]}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
