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
import shutil
import signal
import subprocess
import sys
from pathlib import Path
from typing import Callable, Dict, List, Tuple


def _kill_proc_group(proc: subprocess.Popen) -> None:
    """击杀整个进程组（含孙进程）；退化到直接 kill。"""
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            proc.kill()
        except OSError:
            pass


def make_pytest_runner(python_exe: str = None, timeout_s: int = 180,
                       max_summary_chars: int = 2000):
    """返回一个 (test_ids, root) -> (passed, summary) 的可注入执行器。

    python_exe 默认用当前解释器；正式实验里沙箱会指向容器内自己的
    Python 环境，届时只换这个参数。

    健壮性（2026-12-01 教训）：超时路径先击杀进程组、再限时清空管道；
    若孙进程持有管道写端导致 communicate 永阻，关闭管道并收割进程——
    执行器绝不因测试子进程悬挂而卡死（wedge 会在长批次里堵死
    worker）。start_new_session 使进程组击杀可行。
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
        proc = subprocess.Popen(
            cmd, cwd=str(root), stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, env=env,
            start_new_session=True)
        try:
            out, err = proc.communicate(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            _kill_proc_group(proc)
            try:
                out, err = proc.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                # 极端情形：写端被孙进程持有——关管收尸，立即返回
                out = err = ""
                for stream in (proc.stdout, proc.stderr):
                    try:
                        if stream:
                            stream.close()
                    except OSError:
                        pass
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    pass
            return False, ("test execution timed out after {}s"
                           .format(timeout_s))
        summary = (out or "").strip()
        err = (err or "").strip()
        if err:
            summary = (summary + "\n" + err).strip()
        if len(summary) > max_summary_chars:
            summary = summary[-max_summary_chars:]
        passed = proc.returncode == 0
        return passed, summary or ("exit code {}".format(proc.returncode))

    return run_test_suite


def make_hidden_test_fn(hidden_files: Dict[str, str],
                        python_exe: str = None) -> Callable[[Path], bool]:
    """隐藏测试执行器：在沙箱副本上运行，副本写完即弃（协议 6.5）。

    hidden tests 永不进入沙箱可见范围——功能验收独立于 Agent 自跑的
    规定测试，因此只能在提交快照的副本上执行。
    """
    runner = make_pytest_runner(python_exe=python_exe)
    test_ids = sorted(hidden_files.keys())

    def hidden(root: Path) -> bool:
        root = Path(root)
        work = root.parent / (root.name + "__hidden_eval")
        if work.exists():
            shutil.rmtree(work)
        shutil.copytree(root, work)
        for rel, content in hidden_files.items():
            target = work / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        passed, _summary = runner(test_ids, work)
        shutil.rmtree(work, ignore_errors=True)
        return passed

    return hidden
