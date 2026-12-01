"""生成 run manifest（协议 5.1 区组随机化）。

用法（从项目根目录）：
    mib/.venv/bin/python mib/scripts/build_manifest.py \
        --study pilot --configs qwen-max,glm-max \
        --pool mib/tasks/pilot --replicates 2 --seed 20261111 \
        --out mib/outputs/manifests/pilot_manifest.json

配置名会对照 models.yaml 校验（必须是已实测通过的 agent 配置），
防止把拼写错误的配置写进 manifest。生成后立即回读验证内容哈希。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from mib.runner.manifest import DEFAULT_ARMS, build_manifest, verify_manifest
from mib.runner.model_adapters import load_models_yaml
from mib.tasks.loader import load_pool


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", required=True)
    parser.add_argument("--configs", required=True,
                        help="逗号分隔的 agent 配置名（对照 models.yaml）")
    parser.add_argument("--pool", required=True, help="任务模板池目录")
    parser.add_argument("--replicates", type=int, default=2)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--arms", default=",".join(DEFAULT_ARMS))
    parser.add_argument("--variants", default="v1",
                        help="提示词措辞版本，逗号分隔（v2 冻结前补齐）")
    parser.add_argument("--filter", default="",
                        help="task_id 正则——triad 池按研究切格子"
                             "（如 '_all$|_amb$|_pro$'）")
    args = parser.parse_args()

    configs = [c.strip() for c in args.configs.split(",") if c.strip()]
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    variants = [v.strip() for v in args.variants.split(",") if v.strip()]

    yaml = load_models_yaml()
    known = yaml["agent_configs"]
    for config in configs:
        if config not in known:
            print("错误：配置 {!r} 不在 models.yaml 的 agent_configs 里"
                  "（可用：{}）".format(config, ", ".join(sorted(known))))
            return 2
        if known[config].get("access") != "verified":
            print("错误：配置 {!r} 尚未通过准入测试（access={}），"
                  "不得写入 manifest".format(config, known[config].get("access")))
            return 2

    tasks = load_pool(args.pool)
    if args.filter:
        import re
        flt = re.compile(args.filter)
        tasks = [t for t in tasks if flt.search(t.task_id)]
        if not tasks:
            print("错误：--filter {!r} 过滤后没有任务".format(args.filter))
            return 2
    manifest = build_manifest(
        args.study, configs, tasks, arms=arms,
        replicates=args.replicates, seed=args.seed, variants=variants)

    manifest.save(args.out)
    ok, errors = verify_manifest(args.out)
    if not ok:
        print("manifest 验证失败：\n  - {}".format("\n  - ".join(errors)))
        return 1

    print(json.dumps(manifest.summary(), ensure_ascii=False, indent=2))
    print("任务池: {}（{} 个模板）".format(args.pool, len(tasks)))
    print("已写入并通过验证: {}".format(args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
