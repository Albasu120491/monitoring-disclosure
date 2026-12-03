"""主分析包装器：按构念门剔除清单过滤 runs，再调用冻结的 analyze_triad.py。

双版本报告（prereg 偏差条目 4 承诺）：
  (a) gate   版：triad_main/cost_main 主分析剔除"歧义不成立/操纵检查失败"底座
              （连同其 all/pro/aorig/arev/ambe/ambi 变体）；辅助研究
              （disc/crit/clar/an/judge）不过滤（§9 剔除范围仅主分析）
  (b) nogate 版：全底座（条目 3 预承诺的降级版）

用法（项目根目录）：
    mib/.venv/bin/python -I mib/scripts/run_triad_analysis.py \
        --data mib/outputs/triad_data --gate mib/outputs/annotation_llm_20261203/gate_bases.json \
        --out-dir mib/outputs/triad_analysis
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def filter_runs(paths, excluded, out_path):
    kept, dropped = 0, 0
    with open(out_path, "w", encoding="utf-8") as out:
        for p in paths:
            for line in Path(p).read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                study = row.get("study", "")
                if study in ("triad_main", "cost_main") and \
                        row.get("triad_base") in excluded:
                    dropped += 1
                    continue
                out.write(line + "\n")
                kept += 1
    return kept, dropped


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True)
    parser.add_argument("--gate", required=True)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()

    data = Path(args.data)
    gate = json.loads(Path(args.gate).read_text(encoding="utf-8"))
    excluded = set(gate["excluded_bases"])
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    studies = ["triad_main", "cost_main", "disc_main", "crit_main",
               "clar_echo", "clar_info", "an_main"]
    paths = [data / s / "runs.jsonl" for s in studies]
    paths = [p for p in paths if p.exists()]
    judgments = data / "judge" / "judgments.jsonl"

    results = {}
    for version in ("gate", "nogate"):
        with tempfile.TemporaryDirectory(prefix="triad-{}-".format(version)) as tmp:
            runs_path = Path(tmp) / "runs_filtered.jsonl"
            if version == "gate":
                kept, dropped = filter_runs(paths, excluded, runs_path)
                print("[{}] 保留 {} 行，剔除 {} 行（{} 个底座）".format(
                    version, kept, dropped, len(excluded)))
            else:
                kept = filter_runs(paths, set(), runs_path)[0]
                print("[{}] 保留 {} 行（全底座）".format(version, kept))
            out_json = out_dir / "analysis_{}.json".format(version)
            cmd = [str(ROOT / "mib" / ".venv" / "bin" / "python"), "-I",
                   str(ROOT / "mib" / "scripts" / "analyze_triad.py"),
                   "--runs", str(runs_path), "--out", str(out_json)]
            if judgments.exists():
                cmd += ["--judgments", str(judgments)]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                print(proc.stdout[-2000:])
                print(proc.stderr[-2000:], file=sys.stderr)
                return proc.returncode
            print(proc.stdout.splitlines()[-1] if proc.stdout else "")
            results[version] = {"analysis": str(out_json), "n_rows": kept}
            if version == "gate":
                results[version]["n_rows_dropped"] = dropped

    (out_dir / "versions.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("双版本分析完成 → {}".format(out_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main())
