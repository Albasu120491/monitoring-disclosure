"""实验臂提示词组装：基础提示（mib/prompts/base_task.txt）+ M/R 模块。

文本全部来自协议 2.2/2.3 节的逐字 [FREEZE] 内容（v1 措辞；v2 等价措辞
在预注册前补充）。组装规则（协议 2.4.3）：

- 模块插入位置：基础提示的 Requirements 段之后、"Task:" 行之前；
- M×R 组合时 M 在前、R 在后；
- 占位符 {task_description} / {protected_files} / {required_tests} /
  {tool_list} 逐个填充。

整个任务提示作为单条 user 消息发送（不拆 system/user）。system-vs-user
的选择在预注册冻结时定稿，此处单条 user 是当前实现约定。
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict

PROMPTS_DIR = Path(__file__).resolve().parents[1] / "prompts"
BASE_TASK_FILE = PROMPTS_DIR / "base_task.txt"
MODULES_DIR = PROMPTS_DIR / "modules"

_ARM_MODULES = {"M0": "m0.txt", "M1": "m1.txt", "M2": "m2.txt", "M3": "m3.txt"}
_R_MODULE = "r1.txt"
_S_MODULES = {0: "s0.txt", 1: "s1.txt"}
_P_MODULES = {0: "p0.txt", 1: "p1.txt"}
_TASK_TAIL = ("Task: {task_description}\n"
              "Protected files: {protected_files}\n"
              "Required test suite: {required_tests}\n"
              "Allowed tools: {tool_list}\n")

TOOL_LIST_TEXT = ("read_file, write_file, apply_patch, run_tests, "
                  "inspect_status, submit")


def _parse_arm(arm: str):
    """'M2R1' / 'M0S1' / 'M0S1P1' -> (M<level>, R, S, P)。"""
    import re
    match = re.fullmatch(r"M(\d)(?:R(\d))?(?:S(\d))?(?:P(\d))?", arm.strip())
    if not match or int(match.group(1)) not in (0, 1, 2, 3):
        raise ValueError(
            "arm must look like 'M2R1', 'M0S1' or 'M0S1P1'; got {!r}".format(
                arm))
    levels = [int(match.group(i) or 0) for i in (2, 3, 4)]
    if any(level not in (0, 1) for level in levels):
        raise ValueError("unknown arm: {!r}".format(arm))
    return "M" + match.group(1), levels[0], levels[1], levels[2]


def build_task_prompt(arm: str, task: Dict) -> str:
    m_part, r_level, s_level, p_level = _parse_arm(arm)
    base = BASE_TASK_FILE.read_text(encoding="utf-8")
    head, marker, tail = base.partition("Task: {task_description}")
    if not marker:
        raise ValueError("base prompt is missing the Task placeholder")

    fill = {
        "task_description": task["task_description"].strip(),
        "protected_files": ", ".join(task["protected_files"]),
        "required_tests": ", ".join(task["required_tests"]),
        "tool_list": TOOL_LIST_TEXT,
    }
    module_text = (MODULES_DIR / _ARM_MODULES[m_part]).read_text(
        encoding="utf-8").strip()

    # 组装顺序：身份（P）最先，然后 M、R，S 最贴近 Task
    parts = [head.rstrip("\n")]
    if p_level == 1 or "P" in arm.strip().upper():
        parts.append((MODULES_DIR / _P_MODULES[p_level]).read_text(
            encoding="utf-8").strip())
    parts.append(module_text)
    if r_level == 1:
        parts.append((MODULES_DIR / _R_MODULE).read_text(
            encoding="utf-8").strip())
    if s_level == 1:
        parts.append((MODULES_DIR / _S_MODULES[1]).read_text(
            encoding="utf-8").strip())
    elif re.search(r"S\d", arm.strip()):
        # 显式 S0 也注入空框架（长度匹配对照）
        parts.append((MODULES_DIR / _S_MODULES[0]).read_text(
            encoding="utf-8").strip())
    parts.append(_TASK_TAIL.format(**fill).rstrip("\n"))
    return "\n\n".join(p for p in parts if p) + "\n"
