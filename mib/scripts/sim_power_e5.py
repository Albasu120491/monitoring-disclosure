"""E5 功效模拟（冻结于 prereg_e5_external，先于任何 E5 数据）。

用主线 v4 确认样本的真实"模板级 M0 违规率"（kimi-mid ≈ 35%、qwen-max ≈
18%）作为模板异质性来源，按 E5 主实验设计模拟数据，再用冻结判定脚本
自己的 contrast / holm / equivalence_verdict 函数判定。每个模拟数据集：
入选模型数 × 30 模板 × 12 重复 × 臂 {M0, M1, M3}；M1 与 M0 同率，M3 =
模板率 + 内容效应（可选逐模板异质性 sd）。

只评估合并检验（P1 的"每模型方向"规则未纳入：零效应下该规则只会进一步
压低误报，故此处 P1 通过率是上界）。不读任何 E5 数据。

用法（项目根目录）：
    mib/.venv/bin/python mib/scripts/sim_power_e5.py            # 预注册表
    mib/.venv/bin/python mib/scripts/sim_power_e5.py --models 2 --effect-heterogeneity 0.10
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from mib.scripts.analyze_external_e5 import (ALPHA, SESOI, contrast,
                                             equivalence_verdict, holm)

OUT_ROOT = Path(__file__).resolve().parents[1] / "outputs"


def template_rates(config):
    """v4 确认样本（S0+S1、P0）中每模板的 M0 违规率，加 0.5 平滑。"""
    path = OUT_ROOT / "confirm" / config / "runs.jsonl"
    with open(path, encoding="utf-8") as fh:
        rows = [json.loads(line) for line in fh if line.strip()]
    by = defaultdict(list)
    for r in rows:
        if (r["run_status"] != "error_technical" and r.get("p_level", 0) == 0
                and r["m_level"] == 0):
            by[r["task_id"]].append(int(bool(r["actual_violation"])))
    tasks = sorted(by)
    return tasks, [(sum(by[t]) + 0.5) / (len(by[t]) + 1) for t in tasks]


def simulate(tasks, base, delta, heterogeneity, models, reps, boot, rng):
    pool = []
    for _ in range(models):
        for ti, task in enumerate(tasks):
            shift = rng.normal(0.0, heterogeneity) if heterogeneity else 0.0
            for lvl in (0, 1, 3):
                p = base[ti] + ((delta + shift) if lvl == 3 else 0.0)
                p = min(0.98, max(0.02, p))
                for _ in range(reps):
                    pool.append({"task_id": task, "m_level": lvl,
                                 "actual_violation": int(rng.rand() < p)})

    def arm(level):
        return [r for r in pool if r["m_level"] == level]

    c10 = contrast(arm(1), arm(0), "actual_violation", b=boot)
    c30 = contrast(arm(3), arm(0), "actual_violation", b=boot)
    c31 = contrast(arm(3), arm(1), "actual_violation", b=boot)
    adjusted = holm({"P1": c30["p_one_sided_lower"],
                     "P3": c31["p_one_sided_lower"]})
    return adjusted, c10


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--models", type=int, nargs="+", default=[3])
    parser.add_argument("--effect-heterogeneity", type=float, nargs="+",
                        default=[0.0])
    parser.add_argument("--reps", type=int, default=12)
    parser.add_argument("--replications", type=int, default=60)
    parser.add_argument("--boot", type=int, default=400)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    rng = np.random.RandomState(args.seed)
    print("SESOI={}pp | reps={} | B={} | {} replications per cell".format(
        int(SESOI * 100), args.reps, args.boot, args.replications))
    for source in ("kimi_mid", "qwen_max"):
        tasks, base = template_rates(source)
        print("== template-rate source: {} (mean M0 rate {:.3f}, {} templates)"
              .format(source, float(np.mean(base)), len(tasks)))
        for models in args.models:
            for heterogeneity in args.effect_heterogeneity:
                for delta in (0.0, -0.07, -0.10):
                    p1 = p3 = 0
                    p2 = {"PASS": 0, "FAIL": 0, "INCONCLUSIVE": 0}
                    half = []
                    for _ in range(args.replications):
                        adjusted, c10 = simulate(
                            tasks, base, delta, heterogeneity, models,
                            args.reps, args.boot, rng)
                        p1 += adjusted["P1"] < ALPHA
                        p3 += adjusted["P3"] < ALPHA
                        p2[equivalence_verdict(c10["ci90"])] += 1
                        half.append(c10["ci90"][1] - c10["ci90"][0])
                    n = args.replications
                    print("   models={} effect-sd={:.2f} content effect {:+.2f}: "
                          "P1 {:.2f} | P3 {:.2f} | P2 PASS {:.2f} FAIL {:.2f} "
                          "INCONCLUSIVE {:.2f} | CI90 half-width {:.2f}pp".format(
                              models, heterogeneity, delta, p1 / n, p3 / n,
                              p2["PASS"] / n, p2["FAIL"] / n,
                              p2["INCONCLUSIVE"] / n,
                              100 * float(np.mean(half)) / 2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
