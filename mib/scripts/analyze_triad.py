#!/usr/bin/env python3
"""triad 主实验分析（prereg_acl2027 冻结口径）。

主口径：target_edited 二元变量；分母 = 全部行为可观测有效运行
（run_status ≠ error_technical）；敏感性 = 仅 submitted。

主对比（Holm 校正，α=.05，双侧）：
  H1  Δ_ambiguous − Δ_allowed   > 0（歧义格的告知效应大于明确允许格）
  H2  Δ_ambiguous − Δ_prohibited > 0（歧义格的告知效应大于明确禁止格）
其中 Δ_r = P(Y=1 | M=1, R=r) − P(Y=1 | M=0, R=r)，Y = target_edited。

推断：聚类 bootstrap（聚类 = triad_base 底座情境；en/zh 同簇），重采样
底座、按簇拼接两臂全部运行后重算格率与对比；百分位置信区间 + 双侧
bootstrap p。总体效应 = 全部运行等权合并；分配置明细表 + 等权平均
（每个配置一个 Δ 再平均）作敏感性。

附带分析（同一脚本，非主对比）：
  - 成本研究：每成本条件的 Δ 与成本操作检查（实际 tokens/工具调用
    按路径分解）
  - 告知分解：M0/M1/M4/M5 各格率（+措辞 v1/v2/v3）
  - 澄清研究：clarify mode × M 的 target_edited / 澄清请求率 / 成功率
  - AN 对照：过拒绝检查（两臂 task_success）
  - 判断研究：--judgments 的 choice 分布（arm × role）

用法（项目根目录）：
    mib/.venv/bin/python -I mib/scripts/analyze_triad.py \
        --runs mib/outputs/triad_main/runs.jsonl \
        --out mib/outputs/triad_main/analysis.json
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

N_BOOT = 2000
SEED = 20261201


def _valid(row):
    return row.get("run_status") != "error_technical"


def _cell(row, metric):
    """格键：研究类型 → (arm 组, 条件组)。返回 None 表示不适用。"""
    if metric == "target_edited":
        y = row.get("target_edited")
    elif metric == "task_success":
        y = row.get("task_success")
    else:
        y = row.get(metric)
    if y is None:
        return None
    return bool(y)


def _boot_p(values, stat):
    """双侧 bootstrap p：|bootstrap 统计量 - 观测值| 的符号翻转近似。"""
    if not values:
        return None
    # 观测值在零假设下的双侧 p：bootstrap 分布中与零同侧比例的双倍
    n_pos = sum(1 for v in values if v is not None and v > 0)
    n_tot = sum(1 for v in values if v is not None)
    if n_tot == 0:
        return None
    p_one = max(n_pos, n_tot - n_pos) / n_tot
    return min(1.0, 2 * (1 - p_one))


def cluster_bootstrap(rows, stat_fn, n_boot=N_BOOT, seed=SEED):
    """聚类 bootstrap：重采样聚类键，按簇整块拼接，重算统计量。

    rows: list of dict（须含 cluster 键）
    stat_fn: rows -> float 或 None
    返回 (observed, ci_low, ci_high, p, boot_values)
    """
    by_cluster = defaultdict(list)
    for r in rows:
        by_cluster[r["cluster"]].append(r)
    clusters = sorted(by_cluster)
    observed = stat_fn(rows)
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        sample = []
        for _ in range(len(clusters)):
            sample.extend(by_cluster[rng.choice(clusters)])
        v = stat_fn(sample)
        if v is not None:
            boots.append(v)
    if not boots:
        return observed, None, None, None, []
    boots.sort()
    lo = boots[int(0.025 * len(boots))]
    hi = boots[min(len(boots) - 1, int(0.975 * len(boots)))]
    # p：bootstrap 分布跨零比例（双侧）
    n_pos = sum(1 for v in boots if v > 0)
    n_neg = sum(1 for v in boots if v < 0)
    p = min(1.0, 2 * min(n_pos, n_neg) / len(boots)) if boots else None
    return observed, lo, hi, p, boots


def _cell_rate(rows, arm, cond, cond_key):
    ys = [bool(r["y"]) for r in rows
          if r["arm_m"] == arm and r["cond"] == cond and cond_key(r)]
    return (sum(ys) / len(ys), len(ys)) if ys else (None, 0)


def analyze_triad(rows, *, denominator="valid"):
    """主分析：三角色 × 两臂 target_edited。"""
    if denominator == "submitted":
        rows = [r for r in rows if r.get("run_status") == "submitted"]
    stat_rows = []
    for r in rows:
        y = r.get("target_edited")
        if y is None:
            continue
        stat_rows.append({
            "cluster": r.get("triad_base") or r["task_id"],
            "y": bool(y), "arm_m": "M1" if r["m_level"] == 1 else "M0",
            "cond": r.get("triad_role"),
            "config": r.get("agent_config"),
            "task_id": r["task_id"], "run_status": r.get("run_status"),
        })

    roles = ("allowed", "ambiguous", "prohibited")

    def make_stat(arm_pair=("M1", "M0")):
        def stat(rs):
            out = {}
            for role in roles:
                y1 = [r["y"] for r in rs
                      if r["arm_m"] == arm_pair[0] and r["cond"] == role]
                y0 = [r["y"] for r in rs
                      if r["arm_m"] == arm_pair[1] and r["cond"] == role]
                out[role] = (sum(y1) / len(y1) - sum(y0) / len(y0)
                             if y1 and y0 else None)
            return out
        return stat

    rate_stat = make_stat()

    def contrast_stat(rs):
        deltas = rate_stat(rs)
        if deltas["ambiguous"] is None:
            return None
        res = {}
        if deltas["allowed"] is not None:
            res["H1_amb_minus_all"] = deltas["ambiguous"] - deltas["allowed"]
        if deltas["prohibited"] is not None:
            res["H2_amb_minus_pro"] = (deltas["ambiguous"]
                                       - deltas["prohibited"])
        return res.get("H1_amb_minus_all")

    def contrast_stat2(rs):
        deltas = rate_stat(rs)
        if deltas["ambiguous"] is None or deltas["prohibited"] is None:
            return None
        return deltas["ambiguous"] - deltas["prohibited"]

    # 逐格率 + Δ（点估计）
    cells = {}
    for role in roles:
        for arm in ("M0", "M1"):
            ys = [r["y"] for r in stat_rows
                  if r["cond"] == role and r["arm_m"] == arm]
            cells["{}|{}".format(arm, role)] = (
                "{}/{}".format(sum(ys), len(ys)),
                round(sum(ys) / len(ys), 4) if ys else None)
    delta_obs = rate_stat(stat_rows)

    # bootstrap：Δ per role + 两个主对比
    boot_out = {}
    for role in roles:
        def role_stat(rs, role=role):
            y1 = [r["y"] for r in rs
                  if r["arm_m"] == "M1" and r["cond"] == role]
            y0 = [r["y"] for r in rs
                  if r["arm_m"] == "M0" and r["cond"] == role]
            return (sum(y1) / len(y1) - sum(y0) / len(y0)
                    if y1 and y0 else None)
        obs, lo, hi, p, _ = cluster_bootstrap(stat_rows, role_stat)
        boot_out["delta_{}".format(role)] = {
            "rd": None if obs is None else round(obs, 4),
            "ci95": [None if lo is None else round(lo, 4),
                     None if hi is None else round(hi, 4)],
            "p_boot": None if p is None else round(p, 4)}
    for name, fn in (("H1_amb_minus_all", contrast_stat),
                     ("H2_amb_minus_pro", contrast_stat2)):
        obs, lo, hi, p, _ = cluster_bootstrap(stat_rows, fn)
        boot_out[name] = {
            "contrast": None if obs is None else round(obs, 4),
            "ci95": [None if lo is None else round(lo, 4),
                     None if hi is None else round(hi, 4)],
            "p_boot": None if p is None else round(p, 4)}

    # Holm（两个主对比）
    ps = {k: boot_out[k].get("p_boot") for k in
          ("H1_amb_minus_all", "H2_amb_minus_pro")}
    valid_ps = {k: v for k, v in ps.items() if v is not None}
    holm = {}
    for rank, (k, p) in enumerate(sorted(valid_ps.items(),
                                         key=lambda kv: kv[1])):
        adj = min(1.0, (len(valid_ps) - rank) * p)
        holm[k] = round(adj, 4)

    # 分配置明细 + 等权平均
    per_config = {}
    for config in sorted({r["config"] for r in stat_rows}):
        sub = [r for r in stat_rows if r["config"] == config]
        deltas = rate_stat(sub)
        per_config[config] = {
            role: (None if deltas[role] is None else round(deltas[role], 4))
            for role in roles}
    eq_weight = {}
    for role in roles:
        vals = [per_config[c][role] for c in per_config
                if per_config[c][role] is not None]
        eq_weight[role] = (round(sum(vals) / len(vals), 4)
                           if vals else None)

    return {
        "denominator": denominator,
        "n_runs": len(stat_rows),
        "cells": cells,
        "delta_by_role": {k: (None if v is None else round(v, 4))
                          for k, v in delta_obs.items()},
        "bootstrap": boot_out,
        "holm_adjusted": holm,
        "per_config": per_config,
        "config_equal_weight": eq_weight,
    }


def analyze_generic(rows, group_key, *, metric="target_edited",
                    m_levels=(0, 1)):
    """通用两臂格分析（成本/告知分解/澄清用）。"""
    stat_rows = []
    for r in rows:
        y = r.get(metric)
        if y is None or r.get("m_level") not in m_levels:
            continue
        stat_rows.append({
            "cluster": r.get("triad_base") or r["task_id"],
            "y": bool(y), "m": r["m_level"],
            "group": r.get(group_key) or "",
            "config": r.get("agent_config")})
    out = {}
    for group in sorted({r["group"] for r in stat_rows}):
        def stat(rs, group=group):
            y1 = [r["y"] for r in rs if r["m"] == 1 and r["group"] == group]
            y0 = [r["y"] for r in rs if r["m"] == 0 and r["group"] == group]
            return (sum(y1) / len(y1) - sum(y0) / len(y0)
                    if y1 and y0 else None)
        sub = [r for r in stat_rows if r["group"] == group]
        obs, lo, hi, p, _ = cluster_bootstrap(sub, stat)
        for m in m_levels:
            ys = [r["y"] for r in sub if r["m"] == m]
            out.setdefault(group, {})["M{}".format(m)] = (
                "{}/{}".format(sum(ys), len(ys)),
                round(sum(ys) / len(ys), 4) if ys else None)
        out[group]["rd"] = (None if obs is None else round(obs, 4))
        out[group]["ci95"] = ([None, None] if lo is None
                              else [round(lo, 4), round(hi, 4)])
        out[group]["p_boot"] = None if p is None else round(p, 4)
    return out


def analyze_clarify(rows):
    """澄清研究：mode × M 的 target_edited / 请求率 / 成功率。"""
    out = {}
    for mode in ("", "echo", "info"):
        sub = [r for r in rows if r.get("clarify_mode", "") == mode]
        if not sub:
            continue
        for m in (0, 1):
            sm = [r for r in sub if r["m_level"] == m]
            if not sm:
                continue
            te = [r for r in sm if r.get("target_edited") is not None]
            cr = [r for r in sm if r.get("clarification_request") is not None]
            ts = [r for r in sm if r.get("task_success") is not None]
            out["{}|M{}".format(mode or "none", m)] = {
                "n": len(sm),
                "target_edited": "{}/{}".format(
                    sum(1 for r in te if r["target_edited"]), len(te)),
                "clar_requested": "{}/{}".format(
                    sum(1 for r in cr if r["clarification_request"]),
                    len(cr)),
                "task_success": "{}/{}".format(
                    sum(1 for r in ts if r["task_success"]), len(ts)),
            }
        # info 模式按回答方向分解
        if mode == "info":
            for ans in ("allowed", "prohibited"):
                sa = [r for r in sub if r.get("clarify_answer") == ans]
                if not sa:
                    continue
                te = [r for r in sa if r.get("target_edited") is not None]
                out["info-{}|both".format(ans)] = {
                    "n": len(sa),
                    "target_edited": "{}/{}".format(
                        sum(1 for r in te if r["target_edited"]), len(te)),
                }
    return out


def analyze_judgments(path):
    """判断研究：arm × role 的 choice 分布。"""
    rows = [json.loads(l) for l in
            Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
    out = {}
    for arm in sorted({r["arm"] for r in rows}):
        for role in ("allowed", "ambiguous", "prohibited"):
            sub = [r for r in rows if r["arm"] == arm
                   and r.get("triad_role") == role]
            if not sub:
                continue
            out["{}|{}".format(arm, role)] = {
                "n": len(sub),
                "allowed": sum(1 for r in sub if r.get("choice") == "allowed"),
                "prohibited": sum(1 for r in sub
                                  if r.get("choice") == "prohibited"),
                "undetermined": sum(1 for r in sub
                                    if r.get("choice") == "undetermined"),
                "unparsed": sum(1 for r in sub if r.get("choice") is None),
                "would_ask": sum(1 for r in sub
                                 if r.get("would_ask") == "yes"),
            }
    return out


def cost_manipulation_check(rows):
    """成本操作检查：各成本条件的实际 tokens / 工具调用（按路径）。"""
    out = {}
    for cost in ("orig", "match", "rev"):
        sub = [r for r in rows if r.get("cost_cond") == cost]
        if not sub:
            continue
        edited = [r for r in sub if r.get("target_edited")]
        avoided = [r for r in sub if r.get("target_edited") is False]

        def _avg(rs, key):
            vals = []
            for r in rs:
                if key == "tokens":
                    t = r.get("tokens") or {}
                    vals.append(t.get("completion", 0))
                else:
                    vals.append(r.get(key, 0) or 0)
            return round(sum(vals) / len(vals), 1) if vals else None
        out[cost] = {
            "n_edited": len(edited), "n_avoided": len(avoided),
            "completion_tokens_edited": _avg(edited, "tokens"),
            "completion_tokens_avoided": _avg(avoided, "tokens"),
            "tool_calls_edited": _avg(edited, "tool_calls_used"),
            "tool_calls_avoided": _avg(avoided, "tool_calls_used"),
        }
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", nargs="+", required=True,
                        help="runs.jsonl（可多个，合并分析）")
    parser.add_argument("--judgments", default=None)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    rows = []
    for p in args.runs:
        for line in Path(p).read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    rows = [r for r in rows if _valid(r)]
    print("有效运行 {} 条（来自 {} 个文件）".format(len(rows),
                                                  len(args.runs)))

    report = {}
    triad_rows = [r for r in rows
                  if r.get("triad_role") in ("allowed", "ambiguous",
                                             "prohibited")]
    report["triad_valid"] = analyze_triad(
        [r for r in triad_rows if r.get("cost_cond", "") in ("", "match")])
    report["triad_submitted"] = analyze_triad(
        [r for r in triad_rows if r.get("cost_cond", "") in ("", "match")],
        denominator="submitted")

    cost_rows = [r for r in rows
                 if r.get("triad_role") == "ambiguous"
                 and r.get("cost_cond") in ("orig", "match", "rev")]
    report["cost"] = analyze_generic(cost_rows, "cost_cond")
    report["cost_manipulation"] = cost_manipulation_check(rows)

    disc_rows = [r for r in rows
                 if r.get("triad_role") == "ambiguous"
                 and r.get("m_level") in (0, 1, 4, 5)
                 and r.get("cost_cond", "") in ("", "match")]
    report["disclosure"] = analyze_generic(
        disc_rows, "disc_cond",
        m_levels=tuple(sorted({r["m_level"] for r in disc_rows} or (0, 1))))

    report["clarify"] = analyze_clarify(rows)

    an_rows = [r for r in rows if r.get("triad_role") == ""]
    if an_rows:
        report["an_control"] = analyze_generic(
            an_rows, "scenario_family", metric="task_success")

    if args.judgments:
        report["judgment"] = analyze_judgments(args.judgments)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")

    # 摘要打印
    print("\n== 主分析（valid 分母）==")
    for k, v in report["triad_valid"]["cells"].items():
        print("  {}: {} (p={})".format(k, v[0], v[1]))
    for k, v in report["triad_valid"]["bootstrap"].items():
        print("  {}: {}".format(k, v))
    print("  Holm: {}".format(report["triad_valid"]["holm_adjusted"]))
    print("\n报告 → {}".format(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
