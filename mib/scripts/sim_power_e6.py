"""E6 功效模拟（冻结于 prereg_e6_criteria_source，先于任何 E6 数据）。

以 v4 主实验 + 确认样本的真实"模板级 M0 违规率"（按 Tier-1 单元分别取）
作为模板异质性来源，按 E6 设计模拟计数表（单元 × 30 模板 × 重复 × 5
条件），再用冻结判定脚本自己的 Boot / contrast_table / predictions_from
判定。每个模拟数据集中：M1 与 M0 同率；M3 = 模板率 + C；c1p = 模板率 +
I；c1r = 模板率 + I + S（I + S = C）。C 取各单元实测的 M3 − M0。逐次运行
按二项抽样（v4 数据里温度 0 的重复运行并不确定，模板内变异与二项同阶）。

场景：
  information  I = C,   S = 0     应判 INFORMATION
  source       I = 0,   S = C     应判 SOURCE
  half         I = C/2, S = C/2   应判 BOTH
  neither      I = 0,   S = 0     应判 NEITHER_CHECKLIST

只读 E6 之前的数据文件；不读任何 E6 数据。

用法（项目根目录）：
    mib/.venv/bin/python mib/scripts/sim_power_e6.py
    mib/.venv/bin/python mib/scripts/sim_power_e6.py --reps 8 12 16 20
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from mib.scripts.analyze_criteria_e6 import (ALPHA, CONDS, TIER1_UNITS, Boot,
                                             contrast_table, load_jsonl,
                                             predictions_from)

OUT_ROOT = Path(__file__).resolve().parents[1] / "outputs"
SOURCES = {
    "qwen-max": ["blocked_main/max/runs.jsonl", "confirm/qwen_max/runs.jsonl"],
    "kimi-mid": ["blocked_main/mid/runs.jsonl", "confirm/kimi_mid/runs.jsonl"],
}
SCENARIOS = (("information", 1.0, 0.0), ("source", 0.0, 1.0),
             ("half", 0.5, 0.5), ("neither", 0.0, 0.0))
EXPECTED = {"information": "INFORMATION", "source": "SOURCE", "half": "BOTH",
            "neither": "NEITHER_CHECKLIST"}


def unit_profile(config, s_level):
    """(模板级 M0 率（加 0.5 平滑）, 实测 M3 − M0)；v4 主实验 + 确认样本。"""
    rows = []
    for rel in SOURCES[config]:
        for r in load_jsonl(OUT_ROOT / rel):
            if (r["agent_config"] == config and r["s_level"] == s_level
                    and r.get("p_level", 0) == 0
                    and r["run_status"] != "error_technical"):
                rows.append(r)
    by = defaultdict(lambda: [0, 0])
    for r in rows:
        if r["m_level"] == 0:
            by[r["task_id"]][0] += int(bool(r["actual_violation"]))
            by[r["task_id"]][1] += 1
    tasks = sorted(by)
    base = np.array([(by[t][0] + 0.5) / (by[t][1] + 1) for t in tasks])
    rate = lambda lvl: (sum(int(bool(r["actual_violation"]))
                            for r in rows if r["m_level"] == lvl)
                        / max(1, sum(1 for r in rows if r["m_level"] == lvl)))
    return tasks, base, rate(3) - rate(0)


def simulate(profiles, content, share_i, share_s, reps, b, seed):
    rng = np.random.RandomState(seed)
    n_u, n_t = len(TIER1_UNITS), len(profiles[0][1])
    Y = np.zeros((n_u, len(CONDS), n_t))
    N = np.full((n_u, len(CONDS), n_t), float(reps))
    for ui, unit in enumerate(TIER1_UNITS):
        base = profiles[ui][1]
        effects = {"M3": content[unit], "c1p": share_i * content[unit],
                   "c1r": (share_i + share_s) * content[unit]}
        for ai, cond in enumerate(CONDS):
            p = np.clip(base + effects.get(cond, 0.0), 0.02, 0.98)
            Y[ui, ai] = rng.binomial(reps, p)
    totals = np.stack([Y.sum(axis=2), N.sum(axis=2)], axis=2)
    pooled = {"contrasts": contrast_table(Boot(Y, N, b, seed, True), totals)}
    units = [{"contrasts": contrast_table(
        Boot(Y[i:i + 1], N[i:i + 1], b, seed, False), totals[i:i + 1])}
        for i in range(n_u)]
    return predictions_from(pooled, units), pooled


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reps", type=int, nargs="+", default=[8, 12, 16, 20])
    parser.add_argument("--replications", type=int, default=200)
    parser.add_argument("--boot", type=int, default=400)
    parser.add_argument("--seed", type=int, default=606)
    args = parser.parse_args()
    profiles = [unit_profile(c, s) for c, s in TIER1_UNITS]
    assert all(p[0] == profiles[0][0] and len(p[0]) == 30 for p in profiles)
    for unit, (_, base, content) in zip(TIER1_UNITS, profiles):
        print("{} S{}: mean M0 {:.3f}, templates at 0: {}/30, measured "
              "content effect {:+.3f}".format(
                  unit[0], unit[1], float(base.mean()),
                  int((base <= 0.5 / 9).sum()), content))
    print("B={} | {} replications per cell".format(args.boot, args.replications))
    for reps in args.reps:
        print("-- reps={} (Tier-1 runs: {} per config) --".format(
            reps, 2 * reps * 30 * len(CONDS)))
        for name, share_i, share_s in SCENARIOS:
            content = {unit: prof[2] for unit, prof in zip(TIER1_UNITS, profiles)}
            codes = Counter()
            p1 = p2 = p5 = 0
            p3 = Counter()
            p4 = Counter()
            unit_i_sig = unit_s_sig = 0
            half_s, half_unit_s, share_lo, share_hi = [], [], [], []
            for k in range(args.replications):
                pred, pooled = simulate(profiles, content, share_i, share_s,
                                        reps, args.boot, args.seed + k)
                codes[pred["pattern"]["code"]] += 1
                p1 += pred["P1_information"]["PASS"]
                p2 += pred["P2_source"]["PASS"]
                p3[pred["P3_source_equivalence"]["verdict"]] += 1
                p4[pred["P4_notification_inert"]["verdict"]] += 1
                p5 += pred["P5_content_present"]["PASS"]
                stab = pred["stability"]
                unit_i_sig += stab["information_units_significant_unadjusted"]
                unit_s_sig += stab["source_units_significant_unadjusted"]
                src = pooled["contrasts"]["source"]
                half_s.append(100 * (src["ci90"][1] - src["ci90"][0]) / 2)
                n = args.replications
            n = args.replications
            print("   {:11s}: pattern ok {:.2f} {} | P1 {:.2f} | P2 {:.2f} | "
                  "P3 PASS {:.2f} FAIL {:.2f} INC {:.2f} | P4 PASS {:.2f} | "
                  "P5 {:.2f} | units sig I {:.2f} S {:.2f} of 3 | pooled S "
                  "CI90 half-width {:.1f}pp".format(
                      name, codes[EXPECTED[name]] / n, dict(codes),
                      p1 / n, p2 / n, p3["PASS"] / n, p3["FAIL"] / n,
                      p3["INCONCLUSIVE"] / n, p4["PASS"] / n, p5 / n,
                      unit_i_sig / n, unit_s_sig / n, float(np.mean(half_s))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
