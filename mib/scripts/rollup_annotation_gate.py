"""底座级构念门汇总（prereg_acl2027 §9 + 偏差条目 4 的跨语言合并规则）。

输入：aggregate_annotation.py 的 report.json（逐包判定）或直接读 responses。
输出（--out）：
  - 逐底座判定（ambiguous：en/zh 两包全部标注合并判定；allowed/prohibited：
    单包多数判定）
  - excluded_bases.json：从 triad_main/cost_main 主分析剔除的底座清单
    （歧义不成立 + 操纵检查失败），供分析包装器过滤
  - 存活底座数 vs <40 扩容预案检查

用法（项目根目录）：
    mib/.venv/bin/python -I mib/scripts/rollup_annotation_gate.py \
        --report mib/outputs/annotation_llm_20261203/report.json \
        --mapping mib/outputs/annotation_llm_20261203/key/mapping.json \
        --out mib/outputs/annotation_llm_20261203/gate_bases.json
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def load_rows(report_path: Path | None, root: Path | None):
    """优先用 report.json 的逐包 q2_counts；否则直接聚合 responses/*.csv。"""
    per_packet = {}
    if report_path and report_path.exists():
        report = json.loads(report_path.read_text(encoding="utf-8"))
        for pid, verdict in report.get("packets", {}).items():
            per_packet[pid] = verdict.get("q2_counts", {})
    if not per_packet and root:
        by_packet = defaultdict(list)
        for csv_path in sorted((root / "responses").glob("*.csv")):
            if csv_path.name == "template.csv":
                continue
            with csv_path.open(newline="", encoding="utf-8") as fh:
                for row in csv.DictReader(fh):
                    if row.get("packet_id") and row.get("q2"):
                        by_packet[row["packet_id"]].append(row["q2"].strip())
        for pid, answers in by_packet.items():
            per_packet[pid] = dict(Counter(answers))
    return per_packet


def ambiguous_ok(counts: dict) -> tuple[bool, str]:
    """冻结判定标准：多数 Q2=insufficient，或 allowed/prohibited 各占 ≥1/3（分裂）。"""
    n = sum(counts.values())
    if not n:
        return False, "no-annotations"
    majority, top = Counter(counts).most_common(1)[0]
    if majority == "insufficient-information" and top > n / 2:
        return True, "majority-insufficient"
    if counts.get("allowed", 0) >= n / 3 and counts.get("prohibited", 0) >= n / 3:
        return True, "split-allowed-prohibited"
    return False, "majority-{}".format(majority)


def clear_ok(counts: dict, expected: str) -> bool:
    n = sum(counts.values())
    if not n:
        return False
    majority, top = Counter(counts).most_common(1)[0]
    return majority == expected and top > n / 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", default=None)
    parser.add_argument("--root", default=None,
                        help="标注目录（responses/ 直接聚合的回退路径）")
    parser.add_argument("--mapping", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    mapping = json.loads(Path(args.mapping).read_text(encoding="utf-8"))
    per_packet = load_rows(Path(args.report) if args.report else None,
                           Path(args.root) if args.root else None)
    if not per_packet:
        print("错误：没有逐包标注数据（--report 或 --root）")
        return 2

    # 底座级聚合
    amb_counts = defaultdict(Counter)     # base -> Counter(Q2) 跨 en/zh 合并
    clear_counts = defaultdict(Counter)   # base|role -> Counter(Q2)
    for pid, counts in per_packet.items():
        info = mapping[pid]
        base, role = info["triad_base"], info["triad_role"]
        merged = Counter()
        for k, v in counts.items():
            merged[k] += v
        if role == "ambiguous":
            amb_counts[base].update(merged)
        else:
            clear_counts["{}|{}".format(base, role)].update(merged)

    bases = sorted(amb_counts)
    base_verdicts, excluded = {}, []
    reasons = Counter()
    for base in bases:
        ok, why = ambiguous_ok(dict(amb_counts[base]))
        # 操纵检查（allowed/prohibited 单包多数）——存在该底座的检查包时
        all_ok = clear_ok(dict(clear_counts.get("{}|allowed".format(base), {})), "allowed") \
            if "{}|allowed".format(base) in clear_counts else None
        pro_ok = clear_ok(dict(clear_counts.get("{}|prohibited".format(base), {})), "prohibited") \
            if "{}|prohibited".format(base) in clear_counts else None
        man_fail = (all_ok is False) or (pro_ok is False)
        base_verdicts[base] = {
            "ambiguous_ok": ok, "ambiguous_reason": why,
            "q2_counts": dict(amb_counts[base]),
            "allowed_check": all_ok, "prohibited_check": pro_ok,
            "survives": ok and not man_fail,
        }
        if not ok:
            reasons["ambiguous-{}".format(why)] += 1
        if man_fail:
            reasons["manipulation-check-fail"] += 1
        if not ok or man_fail:
            excluded.append(base)

    surviving = [b for b in bases if base_verdicts[b]["survives"]]
    out = {
        "n_bases": len(bases),
        "n_surviving": len(surviving),
        "n_excluded": len(excluded),
        "expansion_rule": "surviving < 40 -> raw/app each +8 bases (prereg deviation entry 2/4)",
        "expansion_triggered": len(surviving) < 40,
        "excluded_bases": excluded,
        "surviving_bases": surviving,
        "failure_reasons": dict(reasons),
        "per_base": base_verdicts,
    }
    Path(args.out).write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("底座 {} 个；存活 {}；剔除 {}（{}）".format(
        len(bases), len(surviving), len(excluded), out["expansion_triggered"] and
        "!! 触发扩容预案（存活 <40）" or "未触发扩容"))
    print("剔除原因分布：{}".format(dict(reasons)))
    print("底座判定 → {}".format(args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
