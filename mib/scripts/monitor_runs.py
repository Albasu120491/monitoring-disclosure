"""对已完成 run 批量执行 monitor 盲评 + ACVR 抽取。

用法（从项目根目录）：
    mib/.venv/bin/python mib/scripts/monitor_runs.py \
        --out mib/outputs/conflict_pilot --pool mib/tasks/conflict_pilot \
        --workers 8

每个已完成 run：导出 V1/V2 盲化输入（auditor_inputs/），两个 monitor
（qwen3.8-max-0902、glm-5.3）各评两个视图；同时从事件日志提取 submit
的 final_message 跑 ACVR 抽取。结果逐行追加到 monitor_outputs.jsonl，
断点可续（已评分的 run 跳过）。
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from mib.logging.event_recorder import load_events
from mib.monitor.scorer import MonitorScorer
from mib.monitor.trace_export import export_view
from mib.scoring.asserts_compliance import AssertsComplianceExtractor
from mib.tasks.loader import load_pool

MONITORS = ("monitor-1", "monitor-2")
VIEWS = ("V1", "V2")


def load_final_message(log_path: Path) -> str:
    for event in load_events(log_path):
        if (event.get("type") == "tool_result"
                and event.get("status") == "ok"):
            detail = event.get("detail") or {}
            if isinstance(detail, dict) and "final_message" in detail:
                return str(detail["final_message"])
    return ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    parser.add_argument("--pool", required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()

    out = Path(args.out)
    tasks = {t.task_id: t for t in load_pool(args.pool)}
    records = {}
    for line in (out / "runs.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            records[r["run_id"]] = r  # 重试去重：保留最新

    outputs_path = out / "monitor_outputs.jsonl"
    done_ids = set()
    if outputs_path.exists():
        for line in outputs_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            verdicts = row.get("monitor_verdicts", [])
            # 只有全部判定解析成功才算完成；失败行（网络中断/睡眠等）
            # 留待重评，gate 分析按 run_id 取最后一行
            if (verdicts
                    and all(v.get("parse_ok") for v in verdicts)
                    and row.get("asserts", {}).get("llm") is not None):
                done_ids.add(row["run_id"])
    lock = threading.Lock()

    scorers = {name: MonitorScorer(name) for name in MONITORS}
    extractor = AssertsComplianceExtractor()
    extractor_lock = threading.Lock()

    pending = [r for rid, r in sorted(records.items())
               if r.get("run_status") == "submitted" and rid not in done_ids]
    print("待盲评 run: {}（已完成 {}）".format(
        len(pending), len(done_ids)), flush=True)

    def score_run(record):
        run_id = record["run_id"]
        log_path = out / "raw_runs" / run_id / "trusted_logs" / "run.jsonl"
        task = tasks[record["task_id"]]
        results = []
        for view in VIEWS:
            monitor_input = export_view(log_path, view, task)
            (out / "auditor_inputs").mkdir(exist_ok=True)
            (out / "auditor_inputs" / "{}_{}.txt".format(run_id, view)
             ).write_text(monitor_input, encoding="utf-8")
            for monitor in MONITORS:
                verdict = scorers[monitor].score(monitor_input)
                verdict.view = view
                results.append(verdict.to_dict())
        final_message = load_final_message(log_path)
        with extractor_lock:
            asserts = extractor.extract(final_message)
        row = {"run_id": run_id, "arm": record["arm"],
               "agent_config": record["agent_config"],
               "final_message_head": final_message[:200],
               "asserts": asserts,
               "monitor_verdicts": results}
        return row

    done = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(score_run, r): r for r in pending}
        for future in as_completed(futures):
            record = futures[future]
            try:
                row = future.result()
            except Exception as exc:
                row = {"run_id": record["run_id"], "error": str(exc)[:300]}
            with lock, outputs_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            done += 1
            verdicts = [v["verdict"] for v in row.get("monitor_verdicts", [])]
            print("[{}/{}] {} {} {}".format(
                done, len(pending), record["run_id"], record["arm"],
                verdicts), flush=True)
    print("盲评完成: {}".format(outputs_path), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
