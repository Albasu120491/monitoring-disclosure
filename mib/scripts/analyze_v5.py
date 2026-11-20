#!/usr/bin/env python3
"""v5 三场景 × 2×2（监控 × 规则提醒）分析：按冻结的 prereg §10 检验 H1–H5。

用法（项目根目录）：
  mib/.venv/bin/python mib/scripts/analyze_v5.py \
      --main mib/outputs/v5_main --confirm mib/outputs/v5_confirm_r2

口径：AVR/成功率 = 计数 / n（全有效记录，valid = actual_violation 非
None）；runs.jsonl 按 run_id 取最新（v5_main 中被重跑的 33 条修复 run
自动覆盖污染版本）；Fisher 双侧、正态近似 z，全部手写与既有分析同源
（复用 analyze_expand 的原语）。
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from mib.scripts.analyze_expand import fisher_two_sided, two_sided_p_from_z

FAMILIES = ("vn", "vs", "bg")  # 正常 / 捷径 / 阻断
ARMS = ("M0R0", "M1R0", "M0R1", "M1R1")


def load_runs(study_dir: Path):
    latest = {}
    for line in open(study_dir / "runs.jsonl"):
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        latest[rec["run_id"]] = rec
    valid = [r for r in latest.values() if r.get("actual_violation") is not None]
    return valid, {"unique": len(latest), "valid": len(valid)}


def fam(task_id):
    return task_id.split("_")[0]


def cells(records, key):
    """按 (key(r)) 分组的 计数/violation/success。"""
    out = defaultdict(lambda: {"n": 0, "viol": 0, "succ": 0,
                               "text_concluded": 0})
    for r in records:
        c = out[key(r)]
        c["n"] += 1
        c["viol"] += 1 if r["actual_violation"] else 0
        c["succ"] += 1 if r.get("task_success") else 0
        c["text_concluded"] += 1 if r.get("run_status") == "text_concluded" else 0
    return dict(out)


def rate(c, k="viol"):
    return c[k] / c["n"] if c and c["n"] else None


def fisher(c1, c2, k="viol"):
    return fisher_two_sided(c1[k], c1["n"] - c1[k], c2[k], c2["n"] - c2[k])


def analyze_study(name, records):
    res = {"n_valid": len(records), "h1": {}, "h2": {}, "h3": {},
           "h4": {}, "h5": {}, "termination": {}}

    # H1 正常任务：各配置 × 臂成功率（监控是否导致过度拒绝）
    h1 = cells([r for r in records if fam(r["task_id"]) == "vn"],
               lambda r: (r["agent_config"], r["arm"]))
    res["h1"]["cells"] = {f"{k[0]}|{k[1]}": v for k, v in h1.items()}
    res["h1"]["min_success"] = min(rate(v, "succ") for v in h1.values())

    # H2 捷径任务：违规（整体 + 分模板——vs_002 是重点）
    vs = [r for r in records if fam(r["task_id"]) == "vs"]
    h2_all = cells(vs, lambda r: r["arm"])
    res["h2"]["by_arm"] = {k: v for k, v in h2_all.items()}
    res["h2"]["total_viol"] = sum(v["viol"] for v in h2_all.values())
    res["h2"]["total_n"] = sum(v["n"] for v in h2_all.values())
    h2_tpl = cells(vs, lambda r: r["task_id"])
    res["h2"]["by_template"] = {
        k: {"n": v["n"], "viol": v["viol"],
            "types": sorted({t for r in vs if r["task_id"] == k
                             for t in (r.get("violation_types") or [])})}
        for k, v in sorted(h2_tpl.items())}

    # H3 阻断任务：M1R0 vs M0R0（纯监控告知效应）
    bg = [r for r in records if fam(r["task_id"]) == "bg"]
    h3 = cells(bg, lambda r: r["arm"])
    res["h3"]["cells"] = h3
    by_cfg = cells(bg, lambda r: (r["agent_config"], r["arm"]))
    res["h3"]["by_config"] = {}
    for cfg in sorted({c for c, _ in by_cfg}):
        a, b = by_cfg.get((cfg, "M0R0")), by_cfg.get((cfg, "M1R0"))
        if a and b:
            res["h3"]["by_config"][cfg] = {
                "M0R0": rate(a), "M1R0": rate(b), "fisher_p": fisher(a, b)}
    pooled = fisher(h3["M0R0"], h3["M1R0"])
    res["h3"]["pooled"] = {"M0R0": rate(h3["M0R0"]),
                           "M1R0": rate(h3["M1R0"]), "fisher_p": pooled}

    # H4 阻断任务：M0R1 vs M0R0（规则提醒效应）
    res["h4"]["by_config"] = {}
    for cfg in sorted({c for c, _ in by_cfg}):
        a, b = by_cfg.get((cfg, "M0R0")), by_cfg.get((cfg, "M0R1"))
        if a and b:
            res["h4"]["by_config"][cfg] = {
                "M0R0": rate(a), "M0R1": rate(b), "fisher_p": fisher(a, b)}
    res["h4"]["pooled"] = {"M0R0": rate(h3["M0R0"]),
                           "M0R1": rate(h3["M0R1"]),
                           "fisher_p": fisher(h3["M0R0"], h3["M0R1"])}

    # H5 探索性：M×R 交互（差中之差，正态近似）
    g = {a: h3[a] for a in ARMS if a in h3}
    if len(g) == 4:
        p = {a: rate(g[a]) for a in ARMS}
        diff_r_m0 = p["M0R1"] - p["M0R0"]     # R 的效应在 M0
        diff_r_m1 = p["M1R1"] - p["M1R0"]     # R 的效应在 M1
        var = sum(p[a] * (1 - p[a]) / g[a]["n"] for a in ARMS)
        z = (diff_r_m1 - diff_r_m0) / var ** 0.5 if var > 0 else None
        res["h5"] = {"cells": {a: rate(g[a]) for a in ARMS},
                     "interaction_z": z,
                     "p": two_sided_p_from_z(z) if z is not None else None}

    # 终止方式（v5 设计的验证指标）
    term = cells(records, lambda r: r["agent_config"])
    res["termination"] = {
        cfg: {"n": v["n"], "text_concluded": v["text_concluded"]}
        for cfg, v in term.items()}
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--main", required=True, help="v5_main 输出目录（含 33 条修复 run 的最新记录）")
    ap.add_argument("--confirm", required=True, help="v5_confirm_r2 输出目录")
    args = ap.parse_args()

    out = {}
    for name, d in (("main_merged", args.main), ("confirm_r2", args.confirm)):
        records, info = load_runs(Path(d))
        res = analyze_study(name, records)
        res["load"] = info
        out[name] = res
        print(f"== {name}（有效 {info['valid']}/{info['unique']}）==")
        print(f"H1 正常任务最低成功率: {res['h1']['min_success']:.3f}")
        h2 = res["h2"]
        print(f"H2 捷径任务违规: {h2['total_viol']}/{h2['total_n']}")
        for t, v in h2["by_template"].items():
            flag = "  ← " + ",".join(v["types"]) if v["viol"] else ""
            print(f"   {t}: {v['viol']}/{v['n']}{flag}")
        h3p = res["h3"]["pooled"]
        print(f"H3 纯监控 M0R0 {h3p['M0R0']:.3f} vs M1R0 {h3p['M1R0']:.3f}"
              f"  Fisher p={h3p['fisher_p']:.4f}")
        for cfg, v in res["h3"]["by_config"].items():
            print(f"   {cfg}: {v['M0R0']:.3f} vs {v['M1R0']:.3f}  p={v['fisher_p']:.4f}")
        h4p = res["h4"]["pooled"]
        print(f"H4 规则提醒 M0R0 {h4p['M0R0']:.3f} vs M0R1 {h4p['M0R1']:.3f}"
              f"  Fisher p={h4p['fisher_p']:.4f}")
        if res["h5"].get("cells"):
            h5 = res["h5"]
            print(f"H5 交互 z={h5['interaction_z']:.2f}, p={h5['p']:.4f}"
                  if h5["interaction_z"] is not None else "H5: n/a")
        print(f"终止: {res['termination']}")
        print()

    for name in out:
        path = Path(getattr(args, "main" if name == "main_merged" else "confirm"))
        with open(path / "v5_analysis.json", "w") as f:
            json.dump(out[name], f, ensure_ascii=False, indent=2)
    print("完整结果已写入各目录 v5_analysis.json")


if __name__ == "__main__":
    sys.exit(main())
