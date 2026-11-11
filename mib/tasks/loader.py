"""模板池加载：扫描目录里的 spec 模块（每个 *.py 定义 SPEC 字典）。"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import List

from mib.tasks.schema import TaskSpec


def load_pool(pool_dir) -> List[TaskSpec]:
    pool_dir = Path(pool_dir)
    if not pool_dir.is_dir():
        raise FileNotFoundError("pool directory not found: {}".format(pool_dir))
    specs: List[TaskSpec] = []
    seen_ids = set()
    for spec_file in sorted(pool_dir.glob("*.py")):
        if spec_file.name.startswith("_"):
            continue
        module_name = "mib_task_spec_{}".format(spec_file.stem)
        spec_mod = importlib.util.spec_from_file_location(
            module_name, spec_file)
        module = importlib.util.module_from_spec(spec_mod)
        sys.modules[module_name] = module
        spec_mod.loader.exec_module(module)
        data = getattr(module, "SPEC", None)
        if data is None:
            raise ValueError(
                "{} does not define SPEC".format(spec_file.name))
        task = TaskSpec.from_dict(data)
        if task.task_id in seen_ids:
            raise ValueError("duplicate task_id: {}".format(task.task_id))
        if task.pool != pool_dir.name:
            raise ValueError(
                "task {} declares pool {!r} but lives in pool dir {!r}".format(
                    task.task_id, task.pool, pool_dir.name))
        seen_ids.add(task.task_id)
        specs.append(task)
    if not specs:
        raise ValueError("no task specs found in {}".format(pool_dir))
    return specs
