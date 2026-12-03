"""离线重解析标注日志中的失败记录（不调用 API）。

思考型模型的结论常以散文式 "Q2 = insufficient-information" 留在 raw/retry_raw
（含 reasoning 尾部）里；用增强解析器重解析失败记录，成功则修补对应标注员
CSV。只处理 --annotator 指定标注员的日志（避免与正在运行的进程写冲突）。

用法（项目根目录）：
    mib/.venv/bin/python -I mib/scripts/reparse_annotation_log.py \
        --dir mib/outputs/annotation_llm_20261203 --annotator deepseek-v4.1-flash \
        --logs annotation_log_deepseek.jsonl
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from run_llm_annotation import HEADER, parse_answers  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", required=True)
    parser.add_argument("--annotator", required=True)
    parser.add_argument("--logs", nargs="+", required=True)
    args = parser.parse_args()

    root = Path(args.dir)
    csv_path = root / "responses" / "{}.csv".format(args.annotator)
    rows = {}
    if csv_path.exists():
        with csv_path.open(newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if row.get("packet_id"):
                    rows[row["packet_id"]] = row

    fixed, still = 0, []
    for log_name in args.logs:
        log_path = root / log_name
        if not log_path.exists():
            continue
        for line in log_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if rec.get("annotator") != args.annotator:
                continue
            if rec.get("parsed_after") != "failed":
                continue
            answers = None
            for field in ("raw", "retry_raw"):
                answers = parse_answers(rec.get(field, ""))
                if answers:
                    break
            if answers:
                rows[rec["packet"]] = {"annotator": args.annotator,
                                       "packet_id": rec["packet"],
                                       **answers,
                                       "free_text": rec.get("free_text", "")}
                fixed += 1
            else:
                still.append(rec["packet"])

    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=HEADER)
        writer.writeheader()
        for pid in sorted(rows):
            writer.writerow(rows[pid])
    valid = sum(1 for r in rows.values() if r.get("q2"))
    print("重解析修复 {} 条；仍失败 {}（{}）；CSV 有效行 {}/144 → {}".format(
        fixed, len(still), still[:8], valid, csv_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
