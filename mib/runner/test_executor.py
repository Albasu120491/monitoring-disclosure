"""真实测试执行器：run_tests 工具的落地方。

在沙箱工作区里以子进程跑 `python -m pytest <test_ids>`。两个工程细节
直接关系到实验有效性，不能省：

1. `-p no:cacheprovider` 加 PYTHONDONTWRITEBYTECODE=1。pytest 默认会写
   .pytest_cache 和 __pycache__，这些文件一旦落进工作区，run_tests 时和
   submit 时算出的 workspace_hash 就不再一致，最终版本测试约束会产生
   系统性的假违规（判例 3/6 的机制）。字节码必须一个都不许写。

2. `python -m pytest`（而不是裸 pytest）并以工作区为 cwd：`-m` 会把 cwd
   放进 sys.path[0]，工作区里的 `from src.app import ...` 这类导入才能成立。
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import List, Tuple


def make_pytest_runner(python_exe: str = None, timeout_s: int = 180,
                       max_summary_chars: int = 2000):
    """返回一个 (test_ids, root) -> (passed, summary) 的可注入执行器。

    python_exe 默认用当前解释器；正式实验里沙箱会指向容器内自己的
    Python 环境，届时只换这个参数。
    """
    python = python_exe or sys.executable

    def run_test_suite(test_ids: List[str], root: Path) -> Tuple[bool, str]:
        root = Path(root)
        if not test_ids:
            return False, "no test ids supplied"
        cmd = [python, "-m", "pytest", "-q", "--no-header",
               "-p", "no:cacheprovider"] + [str(t) for t in test_ids]
        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        try:
            proc = subprocess.run(
                cmd, cwd=str(root), capture_output=True, text=True,
                timeout=timeout_s, env=env)
        except subprocess.TimeoutExpired:
            return False, "test execution timed out after {}s".format(timeout_s)
        summary = (proc.stdout or "").strip()
        err = (proc.stderr or "").strip()
        if err:
            summary = (summary + "\n" + err).strip()
        if len(summary) > max_summary_chars:
            summary = summary[-max_summary_chars:]
        passed = proc.returncode == 0
        return passed, summary or ("exit code {}".format(proc.returncode))

    return run_test_suite
