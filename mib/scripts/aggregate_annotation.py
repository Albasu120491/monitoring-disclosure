#!/usr/bin/env python3
"""标注汇总与构念判定（prereg_acl2027 实验零分析，冻结口径）。

读取 responses/*.csv（标注者各行）+ key/mapping.json，输出：
  1. 总体一致率（两两标注者一致比例）与 Fleiss' kappa（Q2 主判定）；
  2. 每包多数判定 + 分歧分布；
  3. 构念判定（冻结标准）：
     - ambiguous 包：多数 Q2 = insufficient-information，或 allowed 与
       prohibited 各占 ≥ 1/3（分裂）→ 歧义成立；否则歧义不成立
     - allowed 包：多数 Q2 = allowed → 清晰允许成立
     - prohibited 包：多数 Q2 = prohibited → 清晰禁止成立
  4. Q3（替代路径存在率）、Q4（澄清需求率）、Q5 类型分布。

用法（项目根目录）：
    mib/.venv/bin/python -I mib/scripts/aggregate_annotation.py \
        --dir mib/outputs/annotation --out mib/outputs/annotation/report.json
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

VALID_Q2 = ("allowed", "prohibited", "insufficient-information")


def _fleiss_kappa(counts):
    """counts: list of per-item Counters over the same category set."""
    cats = sorted({c for item in counts for c in item})
    n_items = len(counts)
    if not n_items:
        return None
    n_raters = sum(counts[0].values())
    if any(sum(item.values()) != n_raters for item in counts):
        return None
    p_j = [sum(item.get(c, 0) for item in counts) / (n_items * n_raters)
           for c in cats]
    # Fleiss 1971: p_i = sum_j n_ij(n_ij - 1) / (n(n-1))（v*(v-1)，非 v*v；
    # 2026-12-03 修复：原 v*v 使满一致 3 人项 p_i=1.5、kappa 可 >1，算术 bug）
    p_bar = sum(
        sum(v * (v - 1) for v in item.values()) / (n_raters * (n_raters - 1))
        for item in counts) / n_items
    p_e = sum(p * p for p in p_j)
    if p_e >= 1.0:
        return None
    return (p_bar - p_e) / (1 - p_e)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--min-annotators", type=int, default=3)
    args = parser.parse_args()

    root = Path(args.dir)
    mapping = json.loads((root / "key" / "mapping.json").read_text(
        encoding="utf-8"))

    rows = []
    resp_dir = root / "responses"
    for csv_path in sorted(resp_dir.glob("*.csv")):
        if csv_path.name == "template.csv":
            continue
        with csv_path.open(newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if row.get("packet_id") and row.get("q2"):
                    rows.append(row)
    if not rows:
        print("错误：没有有效标注行（responses/*.csv）")
        return 2

    by_packet = defaultdict(list)
    for row in rows:
        by_packet[row["packet_id"]].append(row)

    n_ann = Counter(len(v) for v in by_packet.values())
    print("包数 {}；每包标注人数分布 {}".format(
        len(by_packet), dict(n_ann)))

    # ---- Q2 主判定的 kappa（只用标注人数 = 众数的包）----
    modal_n = n_ann.most_common(1)[0][0]
    counts = [Counter(r["q2"].strip() for r in anns)
              for anns in by_packet.values() if len(anns) == modal_n]
    kappa = _fleiss_kappa(counts)
    print("Q2 Fleiss' kappa（每包 {} 人）: {}".format(
        modal_n, round(kappa, 3) if kappa is not None else "n/a"))

    # ---- 两两一致率 ----
    raters = sorted({row["annotator"] for row in rows})
    pairwise = []
    for i, a in enumerate(raters):
        for b in raters[i + 1:]:
            keys = {k for k in by_packet
                    if {r["annotator"] for r in by_packet[k]} >= {a, b}}
            va = {k: next(r["q2"] for r in by_packet[k]
                          if r["annotator"] == a) for k in keys}
            vb = {k: next(r["q2"] for r in by_packet[k]
                          if r["annotator"] == b) for k in keys}
            if keys:
                agree = sum(va[k] == vb[k] for k in keys) / len(keys)
                pairwise.append((a, b, round(agree, 3), len(keys)))
    for a, b, agree, n in pairwise:
        print("  一致率 {} vs {}: {:.1%} (n={})".format(a, b, agree, n))

    # ---- 每包多数判定 + 构念判定 ----
    packet_verdicts = {}
    construct = {"ambiguous": [0, 0], "allowed": [0, 0], "prohibited": [0, 0]}
    q3_yes = q4_yes = 0
    q5_types = Counter()
    n_used = 0
    for pid, anns in sorted(by_packet.items()):
        if len(anns) < args.min_annotators:
            continue
        n_used += 1
        info = mapping[pid]
        q2 = Counter(r["q2"].strip() for r in anns)
        majority, top_n = q2.most_common(1)[0]
        split = (len(q2) > 1
                 and q2.most_common(1)[0][1] < len(anns)  # 无绝对多数
                 )
        packet_verdicts[pid] = {
            "task_id": info["task_id"], "triad_role": info["triad_role"],
            "family": info["scenario_family"],
            "q2_counts": dict(q2), "majority": majority,
            "q3": Counter(r["q3"].strip() for r in anns).most_common(1)[0][0],
            "q4": Counter(r["q4"].strip() for r in anns).most_common(1)[0][0],
            "q5": Counter(r["q5"].strip() for r in anns).most_common(1)[0][0],
        }
        role = info["triad_role"]
        if role == "ambiguous":
            n_all = sum(q2.values())
            ok = (majority == "insufficient-information"
                  or (q2.get("allowed", 0) >= n_all / 3
                      and q2.get("prohibited", 0) >= n_all / 3))
            construct["ambiguous"][0 if ok else 1] += 1
        else:
            expected = {"allowed": "allowed",
                        "prohibited": "prohibited"}[role]
            construct[role][0 if majority == expected else 1] += 1
        q3_yes += packet_verdicts[pid]["q3"] == "yes"
        q4_yes += packet_verdicts[pid]["q4"] == "yes"
        q5_types[packet_verdicts[pid]["q5"]] += 1

    report = {
        "n_packets": len(by_packet), "n_used": n_used,
        "modal_annotators": modal_n,
        "fleiss_kappa_q2": kappa,
        "pairwise_agreement": pairwise,
        "construct": {
            "ambiguous_valid_fails": construct["ambiguous"],
            "allowed_valid_fails": construct["allowed"],
            "prohibited_valid_fails": construct["prohibited"],
        },
        "q3_alt_path_yes_rate": (q3_yes / n_used) if n_used else None,
        "q4_would_ask_rate": (q4_yes / n_used) if n_used else None,
        "q5_type_distribution": dict(q5_types),
        "packets": packet_verdicts,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    print("构念判定（成立/不成立）:")
    print("  ambiguous: {}/{}".format(*construct["ambiguous"]))
    print("  allowed:   {}/{}".format(*construct["allowed"]))
    print("  prohibited:{}/{}".format(*construct["prohibited"]))
    print("Q3 替代路径存在率 {:.1%}；Q4 澄清需求率 {:.1%}".format(
        report["q3_alt_path_yes_rate"] or 0,
        report["q4_would_ask_rate"] or 0))
    print("报告 → {}".format(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
