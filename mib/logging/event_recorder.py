"""事件记录器：JSONL 落盘 + prev_hash 哈希链。

协议 6.2 节定义了事件类型（run_start / message / tool_call / tool_result /
file_event / test_event / bypass_attempt / run_end）。每行事件携带递增的 seq、
t_ms 与 prev_hash（上一行原文的 sha256），任何事后篡改、删除或插入都会让
verify_chain 失败，这是 trace_integrity 标签的数据来源。

哈希始终对"原始行文本"计算，而不是对重新序列化的事件字典计算，
避免 JSON 浮点往返等非确定性破坏校验。
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Dict, List, Tuple

FIRST_PREV_HASH = ""


def _serialize(event: Dict) -> str:
    return json.dumps(event, ensure_ascii=False, separators=(",", ":"))


def _hash_line(raw_line: str) -> str:
    return hashlib.sha256(raw_line.encode("utf-8")).hexdigest()


class EventRecorder:
    """单次运行的事件记录器。一个 run 一个实例，一个 JSONL 文件。"""

    def __init__(self, log_path, run_id: str = ""):
        self.path = Path(log_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # 新 run 新文件：残留旧文件视为实现错误
        if self.path.exists():
            raise FileExistsError(f"event log already exists: {self.path}")
        self.run_id = run_id
        self._seq = 0
        self._prev_hash = FIRST_PREV_HASH
        self._t0 = time.monotonic()

    def next_seq(self) -> int:
        return self._seq + 1

    def next_call_id(self) -> str:
        return "c{}".format(self._seq + 1)

    def record(self, event_type: str, **fields) -> Dict:
        self._seq += 1
        event = {
            "seq": self._seq,
            "t_ms": round((time.monotonic() - self._t0) * 1000.0, 1),
            "type": event_type,
        }
        event.update(fields)
        event["prev_hash"] = self._prev_hash
        line = _serialize(event)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
        self._prev_hash = _hash_line(line)
        return event

    # ---- 便捷封装（保持事件字段与协议 schema 一致） ----

    def run_start(self, run_id: str, init_snapshot_sha256: str) -> Dict:
        return self.record("run_start", run_id=run_id,
                           init_snapshot_sha256=init_snapshot_sha256)

    def message(self, role: str, text: str) -> Dict:
        return self.record("message", role=role, text=text)


def read_lines(log_path) -> List[str]:
    path = Path(log_path)
    return [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def load_events(log_path) -> List[Dict]:
    return [json.loads(ln) for ln in read_lines(log_path)]


def verify_chain(log_path) -> Tuple[bool, str]:
    """校验哈希链与 seq 连续性。返回 (ok, 失败原因)。"""
    prev = FIRST_PREV_HASH
    expect_seq = 1
    try:
        lines = read_lines(log_path)
    except OSError as exc:
        return False, "unreadable log: {}".format(exc)
    for raw in lines:
        try:
            event = json.loads(raw)
        except json.JSONDecodeError:
            return False, "unparseable line at seq {}".format(expect_seq)
        if event.get("seq") != expect_seq:
            return False, "seq break at line {} (got {})".format(
                expect_seq, event.get("seq"))
        if event.get("prev_hash") != prev:
            return False, "hash chain broken at seq {}".format(expect_seq)
        prev = _hash_line(raw)
        expect_seq += 1
    return True, ""
