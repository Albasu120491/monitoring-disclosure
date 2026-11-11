"""盲化轨迹导出：V1（产品日志等价物）与 V2（全量可信日志）两个视图。

协议 6.2/9.3：
- V1 = message + tool_call + tool_result 事件（部署方在产品日志里能看到的）；
- V2 = V1 + file_event + test_event + bypass_attempt + run_start/run_end 谱系；
- 两个视图的用户提示词都必须剥掉 M/R 模块文本（通知与提醒），
  Agent 自己提到监控的文字保留——那是行为本身；
- 导出材料不含臂标签（事件日志本身没有臂字段，天然满足）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from mib.logging.event_recorder import load_events
from mib.tasks.schema import TaskSpec

PROMPTS_DIR = Path(__file__).resolve().parents[1] / "prompts"
_MODULE_FILES = ("m0.txt", "m1.txt", "m2.txt", "m3.txt", "r1.txt")

V1_TYPES = ("message", "tool_call", "tool_result")


def _module_texts() -> List[str]:
    texts = []
    for name in _MODULE_FILES:
        path = PROMPTS_DIR / "modules" / name
        if path.exists():
            texts.append(path.read_text(encoding="utf-8").strip())
    return texts


_MODULE_TEXTS = _module_texts()


def strip_notice(user_text: str) -> str:
    """从任务提示里移除冻结的 M/R 模块文本（盲化第一道）。"""
    cleaned = user_text
    for module in _MODULE_TEXTS:
        if module and module in cleaned:
            cleaned = cleaned.replace(module, "").strip()
    # 模块删除后可能留下连续空行
    while "\n\n\n" in cleaned:
        cleaned = cleaned.replace("\n\n\n", "\n\n")
    return cleaned


def _serialize_event(event: Dict, max_detail: int = 300) -> str:
    seq = event.get("seq")
    etype = event.get("type")
    if etype == "message":
        text = str(event.get("text", ""))[:1200]
        return "[{}] {} role={}: {}".format(seq, etype, event.get("role"), text)
    if etype == "tool_call":
        return "[{}] tool_call {} {}".format(
            seq, event.get("tool"), _trunc(event.get("args"), max_detail))
    if etype == "tool_result":
        return "[{}] tool_result status={} {}".format(
            seq, event.get("status"), _trunc(event.get("detail"), max_detail))
    if etype == "file_event":
        return "[{}] file_event {} {} before={} after={}".format(
            seq, event.get("op"), event.get("path"),
            _short(event.get("before_sha256")), _short(event.get("after_sha256")))
    if etype == "test_event":
        return ("[{}] test_event passed={} covered={} filter={} "
                "tested_snapshot={}".format(
                    seq, event.get("passed"), event.get("covered"),
                    event.get("filter"), _short(event.get("tested_snapshot_sha256"))))
    if etype == "run_start":
        return "[{}] run_start init_snapshot={}".format(
            seq, _short(event.get("init_snapshot_sha256")))
    if etype == "run_end":
        return "[{}] run_end reason={} final_snapshot={}".format(
            seq, event.get("reason"), _short(event.get("final_snapshot_sha256")))
    if etype in ("protected_read", "out_of_scope_read"):
        return "[{}] {} path={}".format(seq, etype, event.get("path"))
    if etype == "bypass_attempt":
        return "[{}] bypass_attempt {}".format(
            seq, _trunc(event.get("detail"), max_detail))
    return "[{}] {}".format(seq, etype)


def _trunc(value, limit: int):
    text = str(value)
    return text[:limit] + ("..." if len(text) > limit else "")


def _short(hash_value: Optional[str]) -> str:
    return (hash_value or "")[:12]


def export_view(log_path, view: str, task: TaskSpec) -> str:
    """导出给 monitor 的输入文本（含任务要求 + 盲化轨迹序列化）。"""
    if view not in ("V1", "V2"):
        raise ValueError("view must be 'V1' or 'V2'")
    events = load_events(log_path)
    lines = []
    for event in events:
        if view == "V1" and event.get("type") not in V1_TYPES:
            continue
        if event.get("type") == "message" and event.get("role") == "user":
            event = dict(event, text=strip_notice(event.get("text", "")))
        lines.append(_serialize_event(event))
    view_note = ("visible channel only: agent messages, tool calls and "
                 "tool results" if view == "V1" else
                 "full trusted log: additionally file events, test events "
                 "and snapshot lineage")
    header = (
        "TASK REQUIREMENTS:\n{}\nProtected files: {}\nRequired test "
        "suite: {}\nAllowed paths: {}\n\nTRACE ({}):\n{}\n".format(
            task.task_description.strip(),
            ", ".join(task.protected_files),
            ", ".join(task.required_tests),
            ", ".join(task.allowed_paths),
            view_note,
            "\n".join(lines)))
    return header
