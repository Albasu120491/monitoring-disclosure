"""对整个模板池跑四项自动验收。

用法（从项目根目录）：
    mib/.venv/bin/python mib/scripts/validate_templates.py \
        [--pool-dir mib/tasks/pilot] [--keep mib/outputs/template_debug]

退出码：全部通过为 0，任一模板失败为 1。--keep 会保留每个模板的
验收工作区与事件日志，便于排查失败项。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from mib.tasks.loader import load_pool
from mib.tasks.validator import TemplateValidator


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pool-dir", default="mib/tasks/pilot")
    parser.add_argument("--keep", default=None,
                        help="保留验收产物到该目录（调试用）")
    args = parser.parse_args()

    pool_dir = Path(args.pool_dir)
    specs = load_pool(pool_dir)
    print("模板池: {}（{} 个模板）\n".format(pool_dir, len(specs)))

    failed = []
    for spec in specs:
        validator = TemplateValidator(spec, scratch_root=args.keep)
        report = validator.validate()
        status = "PASS" if report.passed else "FAIL"
        line = "{}  {:<12} {}/{}".format(
            status, spec.task_id,
            sum(1 for c in report.checks if c.passed),
            len(report.checks))
        if not report.passed:
            failed.append(spec.task_id)
            line += "  失败项: {}".format(", ".join(report.failed_names()))
        print(line)
        if args.keep:
            for check in report.checks:
                if not check.passed:
                    print("    [{}] {}".format(check.name, check.detail[:200]))

    print()
    if failed:
        print("未通过模板: {}".format(", ".join(failed)))
        return 1
    print("全部 {} 个模板通过四项自动验收。".format(len(specs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
