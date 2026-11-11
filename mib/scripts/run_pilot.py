"""执行 pilot（或任意 manifest 研究）。

用法（从项目根目录）：
    mib/.venv/bin/python mib/scripts/run_pilot.py \
        --manifest mib/outputs/manifests/pilot_manifest.json \
        --pool mib/tasks/pilot --out mib/outputs/pilot --workers 8

断点续跑：重复执行同一命令即可（状态库会跳过 completed、重试预算内
的故障 run）。out 目录下放一个 STOP 文件可在运行间优雅暂停。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from mib.runner.executor import RunExecutor


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--pool", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--configs", default=None,
                        help="逗号分隔，默认 manifest 全部配置")
    args = parser.parse_args()

    configs = ([c.strip() for c in args.configs.split(",") if c.strip()]
               if args.configs else None)
    executor = RunExecutor(args.manifest, args.pool, args.out)
    try:
        executor.run_all(configs=configs, max_workers=args.workers)
    finally:
        executor.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
