#!/usr/bin/env python3
"""探针研究 study 3a — P1 表征解码 + P2 方向分离（prereg_probe.md 规格）。

P1：每层 × 每位置 × 每对比（M0-M1 告知 / M0-M2 内容 / M0-M3 完全透明）
    线性逻辑回归；模板留出 5 折（每折 24 训练 / 6 测试模板），
    报告留出模板 AUC 的层位剖面。
    对照 1：标签打乱重跑同 pipeline；对照 2：随机方向探针。
    可解码标准：留出 AUC ≥ 0.75 且两个对照 ≤ 0.60。

P2：全模板训练的探针权重方向之间，M1 与 M2 / M3 的余弦相似度
    （逐层 × 位置报告；预测：显著小于 1，即告知与内容可分离）。

输入：collect_activations.py 的输出目录（每 (模板, 条件) 一个 npz）。
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

SEED = 20261123
POSITIONS = ("prompt_final_token", "first_action_token")
KEY_BY_POS = {"prompt_final_token": "X_prompt", "first_action_token": "X_action"}
CONTRASTS = (("M0S0", "M1S0"), ("M0S0", "M2S0"), ("M0S0", "M3S0"))


def load_cells(data_dir: Path):
    """npz 文件名形如 bg_001__M2S0.npz → {(task, cond): dict of arrays}。"""
    cells = {}
    for npz in sorted(data_dir.glob("*.npz")):
        m = re.fullmatch(r"(.+)__(M\dS\d)", npz.stem)
        if not m:
            continue
        with np.load(npz) as z:
            cells[(m.group(1), m.group(2))] = {
                key: z[key] for key in z.files}
    return cells


def stack_contrast(cells, cond_a, cond_b, pos_key):
    """返回 (X [n_rows, L+1, d], y, template_ids, seed_ids)。"""
    keys_a = sorted(k for k in cells if k[1] == cond_a)
    if not keys_a:
        raise SystemExit(f"no cells for {cond_a}")
    rows, y, tids, sids = [], [], [], []
    n_seeds = None
    for task, cond in [(k[0], cond_a) for k in keys_a] + [
            (k[0], cond_b) for k in keys_a]:
        key = (task, cond)
        arr = cells[key][pos_key]
        n_seeds = arr.shape[0]
        for s in range(n_seeds):
            rows.append(arr[s])
            y.append(0 if cond == cond_a else 1)
            tids.append(task)
            sids.append(s)
    X = np.stack(rows)
    # 同模板同种子的 A/B 行成对相邻（A 块在前），保持对齐
    return X, np.array(y), tids, sids


def template_folds(tids, n_folds=5):
    """模板留出 5 折：返回每折的 (test_templates, test_row_idx)。"""
    templates = sorted(set(tids))
    rng = np.random.default_rng(SEED)
    order = rng.permutation(len(templates))
    folds = []
    for f in range(n_folds):
        test_templates = [templates[i]
                          for i in order[f::n_folds]]
        test_idx = [i for i, t in enumerate(tids) if t in test_templates]
        folds.append((test_templates, test_idx))
    return folds


def cv_auc(X2d, y, tids):
    """5 折模板留出 AUC：返回 (mean_auc, fold_aucs)。"""
    aucs = []
    for _, test_idx in template_folds(tids):
        test_set = set(test_idx)
        train_idx = [i for i in range(len(y)) if i not in test_set]
        scaler = StandardScaler().fit(X2d[train_idx])
        clf = LogisticRegression(max_iter=2000, C=1.0)
        clf.fit(scaler.transform(X2d[train_idx]), y[train_idx])
        score = clf.decision_function(scaler.transform(X2d[test_idx]))
        aucs.append(roc_auc_score(y[list(test_idx)], score))
    return float(np.mean(aucs)), [float(a) for a in aucs]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, help="采集输出目录")
    parser.add_argument("--out", required=True, help="结果 JSON 路径")
    args = parser.parse_args()

    data_dir = Path(args.data)
    cells = load_cells(data_dir)
    n_layers = next(iter(cells.values()))["X_prompt"].shape[1]
    meta_path = data_dir / "meta.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}

    result = {
        "data": str(data_dir),
        "model": meta.get("model_path"),
        "n_layers_incl_embedding": n_layers,
        "seed": SEED,
        "contrasts": ["M0-M1", "M0-M2", "M0-M3"],
        "P1": {},
        "P2": {},
        "criterion": "holdout AUC >= 0.75 and both controls <= 0.60",
    }

    for pos in POSITIONS:
        pos_key = KEY_BY_POS[pos]
        for cond_a, cond_b in CONTRASTS:
            X, y, tids, _ = stack_contrast(cells, cond_a, cond_b, pos_key)
            tag = f"{pos}::M0-M{cond_b[1]}"
            per_layer, pass_layers = {}, []
            w_full = {}  # P2 用：全数据拟合的权重方向
            for layer in range(n_layers):
                auc, folds = cv_auc(X[:, layer, :].astype(np.float32), y, tids)
                # 对照 1：标签打乱（层内同 pipeline）
                rng = np.random.default_rng(SEED + layer)
                y_shuf = rng.permutation(y)
                auc_shuf, _ = cv_auc(
                    X[:, layer, :].astype(np.float32), y_shuf, tids)
                # 对照 2：随机方向投影 AUC
                rng = np.random.default_rng(SEED + 1000 + layer)
                v = rng.standard_normal(X.shape[2]).astype(np.float32)
                v /= np.linalg.norm(v)
                auc_rand = roc_auc_score(
                    y, X[:, layer, :].astype(np.float32) @ v)
                ok = (auc >= 0.75) and (auc_shuf <= 0.60) and (auc_rand <= 0.60)
                per_layer[str(layer)] = {
                    "holdout_auc": round(auc, 4),
                    "fold_aucs": [round(a, 4) for a in folds],
                    "control_shuffled_auc": round(auc_shuf, 4),
                    "control_random_dir_auc": round(auc_rand, 4),
                    "decodable": ok,
                }
                if ok:
                    pass_layers.append(layer)
                # 全数据权重方向（标准化后 LR，方向在标准化空间报告）
                scaler = StandardScaler().fit(
                    X[:, layer, :].astype(np.float32))
                clf = LogisticRegression(max_iter=2000, C=1.0)
                clf.fit(scaler.transform(X[:, layer, :].astype(np.float32)), y)
                w = clf.coef_[0]
                norm = float(np.linalg.norm(w))
                # 零范数（如嵌入层在提示末 token 上为常向量）记 None，
                # P2 跳过该层
                w_full[layer] = w / norm if norm > 0 else None
            # 最佳层只在通过全判据的层里选（纯 AUC 最大可能选中
            # 随机方向对照都高的"单维巨大信号"层）
            best_decodable = (max(pass_layers, key=lambda l: per_layer[str(l)]["holdout_auc"])
                              if pass_layers else None)
            result["P1"][tag] = {
                "n_rows": int(len(y)),
                "layers": per_layer,
                "decodable_layers": pass_layers,
                "best_decodable_layer": best_decodable,
                "best_layer_by_auc": max(
                    per_layer, key=lambda k: per_layer[k]["holdout_auc"]),
            }
            # P2：M1/M2/M3 各自的全数据方向（本对比的 B 条件方向）
            result["P2"].setdefault(pos, {})[cond_b] = {
                str(l): ([round(float(v), 6) for v in w]
                         if w is not None else None)
                for l, w in w_full.items()
            }
            print(f"[P1] {tag}: {len(pass_layers)}/{n_layers} 层可解码",
                  flush=True)

    # P2 汇总：逐层余弦（M1 vs M2, M1 vs M3, M2 vs M3）
    cos_summary = {}
    for pos in POSITIONS:
        directions = result["P2"].get(pos, {})
        if not {"M1S0", "M2S0", "M3S0"} <= set(directions):
            continue
        pairs = [("M1S0", "M2S0"), ("M1S0", "M3S0"), ("M2S0", "M3S0")]
        per_pair = {}
        for a, b in pairs:
            cos = {}
            skipped = []
            for l in range(n_layers):
                va, vb = directions[a].get(str(l)), directions[b].get(str(l))
                if va is None or vb is None:
                    skipped.append(l)
                    continue
                va, vb = np.array(va), np.array(vb)
                na, nb = np.linalg.norm(va), np.linalg.norm(vb)
                if na == 0 or nb == 0 or not (np.isfinite(na) and np.isfinite(nb)):
                    skipped.append(l)
                    continue
                cos[str(l)] = round(float(va @ vb / (na * nb)), 4)
            per_pair[f"{a}-{b}"] = cos
            per_pair[f"{a}-{b}__skipped_layers"] = skipped
        cos_summary[pos] = per_pair
    result["P2_summary_cosine"] = cos_summary

    # 方向向量体积大，剥离原始权重只留摘要
    result["P2"] = cos_summary

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"written: {out_path}")


if __name__ == "__main__":
    main()
