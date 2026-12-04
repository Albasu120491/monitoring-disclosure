"""补跑一个研究目录里状态为 interrupted 的 run（E5 偏差 3）。

只重跑 interrupted（completed / error_technical 一律不动），走执行器自己的
execute_run：旧产物归档为 <run_id>_attemptN，attempts 递增，结果照常追加到
runs.jsonl 并写入状态库。须在仓库根目录、harness venv 下运行：

    rerun_interrupted.py --manifest M --pool P --out OUT [--workers N] [--dry-run]

输出只含 run_id / 臂 / 模板 / run_status，不含任何结果变量。
"""
import argparse
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))

from mib.runner.executor import RunExecutor


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--pool", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    ex = RunExecutor(args.manifest, args.pool, args.out)
    try:
        ids = sorted(r[0] for r in ex.db.conn.execute(
            "SELECT run_id FROM run_states WHERE status = 'interrupted'"))
        entries = {r.run_id: r for r in ex.manifest.runs}
        todo = [entries[i] for i in ids]
        print("interrupted runs: {} {}".format(len(todo), ids), flush=True)
        if args.dry_run or not todo:
            return 0
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(ex.execute_run, run): run for run in todo}
            for fut in as_completed(futures):
                run = futures[fut]
                try:
                    rec = fut.result()
                except Exception as exc:  # 兜底：单 run 异常不拖垮整批
                    rec = {"error": str(exc)[:300]}
                print("{} {} {} {}".format(
                    run.run_id, run.arm, run.task_id,
                    rec.get("run_status", rec.get("error", "skipped"))),
                    flush=True)
        print("状态汇总: {}".format(ex.db.counts()), flush=True)
    finally:
        ex.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
