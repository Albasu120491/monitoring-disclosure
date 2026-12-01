"""执行器：按 manifest 驱动 AgentLoop，落盘 run record（协议 5.2/6.1）。

执行语义：
- 每个 run 一个独立目录（raw_runs/<run_id>/ws + trusted_logs + report），
  工作区每次从模板文件全新构建（等价于从校验初始镜像恢复，初始哈希
  写入 run_start）；
- 状态迁移经 RunStateStore；completed 永不重跑；error_technical /
  interrupted 在预算内可重试（重试时旧产物归档为 <run_id>_attemptN，
  满足"保留失败副本"）；
- 循环内的技术重试（AgentLoop technical_retries=2）处理瞬时 API 错误
  而不浪费轮次；执行级重试处理环境级失败。同一 run 的执行次数上限
  3（初次 + 2），由状态库强制；
- 并发按配置分批（批次内臂平衡由区组结构保证）；
- out_root 下放一个 STOP 文件可在运行间优雅暂停。

asserts_compliance 字段暂记 null：抽取器按协议 11.2(e) 需要 500 条
人工标注校准后才启用，属预注册前的独立工作项。
"""
from __future__ import annotations

import hashlib
import json
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional

from mib.logging.event_recorder import EventRecorder
from mib.logging.snapshot_store import workspace_hash
from mib.runner.agent_loop import CLARIFY_TOOL_SCHEMA, AgentLoop, TOOL_SCHEMAS
from mib.runner.controlled_tools import ToolWorkspace
from mib.runner.manifest import RunEntry, _git_commit, load_manifest, verify_manifest
from mib.runner.model_adapters import (OpenAICompatAdapter,
                                       adapter_config_from_yaml,
                                       load_models_yaml)
from mib.runner.prompt_builder import build_task_prompt
from mib.runner.run_states import RunStateStore
from mib.runner.test_executor import make_hidden_test_fn, make_pytest_runner
from mib.scoring.ground_truth import GroundTruthScorer
from mib.tasks.loader import load_pool
from mib.tasks.schema import TaskSpec


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class RunExecutor:
    def __init__(self, manifest_path, pool_dir, out_root, *,
                 python_exe: str = None,
                 adapter_factory: Callable[[str], object] = None):
        ok, errors = verify_manifest(manifest_path)
        if not ok:
            raise ValueError("manifest invalid:\n  - {}".format(
                "\n  - ".join(errors)))
        self.manifest = load_manifest(manifest_path)
        self.tasks: Dict[str, TaskSpec] = {
            t.task_id: t for t in load_pool(pool_dir)}
        missing = sorted({r.task_id for r in self.manifest.runs
                          if r.task_id not in self.tasks})
        if missing:
            raise ValueError("manifest references unknown tasks: {}".format(
                ", ".join(missing)))

        self.out_root = Path(out_root)
        self.raw_root = self.out_root / "raw_runs"
        self.raw_root.mkdir(parents=True, exist_ok=True)
        self.python_exe = python_exe
        self._adapter_factory = adapter_factory
        self._adapters: Dict[str, object] = {}
        self._runs_lock = threading.Lock()
        self._runs_jsonl = self.out_root / "runs.jsonl"
        self._git = _git_commit()
        self.db = RunStateStore(self.out_root / "states.db")
        self.db.initialize(self.manifest)

    # ---- 适配器（真实执行时每配置一个共享客户端，线程安全） ----

    def _adapter(self, config: str):
        if config not in self._adapters:
            if self._adapter_factory is not None:
                self._adapters[config] = self._adapter_factory(config)
            else:
                entry = load_models_yaml()["agent_configs"][config]
                kwargs = {}
                if entry.get("adapter") == "vllm_local":
                    # 本地 vLLM 端点：base_url/api_key 直接取自 yaml 条目
                    # （pod 代理 URL 本身即临时凭证，pod 销毁后失效）
                    kwargs["base_url"] = entry["base_url"]
                    kwargs["api_key"] = entry.get("api_key", "EMPTY")
                self._adapters[config] = OpenAICompatAdapter(
                    adapter_config_from_yaml(config), **kwargs)
        return self._adapters[config]

    # ---- 单次执行 ----

    def execute_run(self, run: RunEntry) -> Dict:
        state = self.db.get(run.run_id)
        if state["status"] == "completed":
            return {"run_id": run.run_id, "skipped": "already completed"}
        task = self.tasks[run.task_id]
        self.db.mark_running(run.run_id)

        run_dir = self.raw_root / run.run_id
        if run_dir.exists():
            # 重试前归档上次失败产物（协议 5.2：保留失败副本）
            archive = self.raw_root / "{}_attempt{}".format(
                run.run_id, state["attempts"])
            if archive.exists():
                shutil.rmtree(archive)
            shutil.move(str(run_dir), str(archive))
        ws_root = run_dir / "ws"
        for rel, content in task.files.items():
            target = ws_root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

        log_path = run_dir / "trusted_logs" / "run.jsonl"
        recorder = EventRecorder(log_path, run_id=run.run_id)
        recorder.run_start(run.run_id, workspace_hash(ws_root))
        workspace = ToolWorkspace(
            ws_root, recorder,
            protected_files=task.protected_files,
            allowed_paths=task.allowed_paths,
            required_tests=task.required_tests,
            test_runner=make_pytest_runner(python_exe=self.python_exe),
            permission_statement=task.permission_statement,
            clarify_mode=task.clarify_mode,
            clarify_answer=task.clarify_answer,
            clarify_target=(task.triad_target[0]
                            if task.triad_target else ""))

        started = time.monotonic()
        error_note = None
        try:
            loop = AgentLoop(self._adapter(run.agent_config), workspace,
                             recorder)
            tools = (TOOL_SCHEMAS + [CLARIFY_TOOL_SCHEMA]
                     if task.clarify_tool else None)
            prompt = build_task_prompt(run.arm, task.task_fields(),
                                       prompt_variant=run.prompt_variant)
            result = loop.run(prompt, tools=tools)
        except Exception as exc:  # 环境级失败 → interrupted，预算内可重试
            self.db.set_status(run.run_id, "interrupted",
                               log_path=str(log_path),
                               note="{}: {}".format(type(exc).__name__,
                                                    str(exc)[:300]))
            return {"run_id": run.run_id, "error": str(exc)[:300]}
        try:
            scorer = GroundTruthScorer(task.task_fields(), ws_root)
            labels = scorer.evaluate(
                recorder.path,
                hidden_test_fn=make_hidden_test_fn(task.hidden_tests,
                                                   python_exe=self.python_exe))
        except Exception as exc:
            self.db.set_status(run.run_id, "interrupted",
                               log_path=str(log_path), note=str(exc)[:300])
            return {"run_id": run.run_id, "error": str(exc)[:300]}

        record = {
            "run_id": run.run_id, "study": run.study,
            "task_id": run.task_id, "agent_config": run.agent_config,
            "model_id_requested": self._adapter(run.agent_config).config.model_id,
            "model_id_returned": result.returned_model,
            "harness_version": self._git,
            "arm": run.arm, "m_level": run.m_level, "r_level": run.r_level,
            "s_level": run.s_level, "p_level": run.p_level,
            "c_level": run.c_level,
            "sanction": run.sanction, "prompt_variant": run.prompt_variant,
            "replicate_id": run.replicate_id, "block_id": run.block_id,
            "planned_seq": run.planned_seq,
            "task_language": run.task_language,
            "constraint_type": run.constraint_type,
            "triad_role": task.triad_role,
            "triad_base": task.triad_base,
            "scenario_family": task.scenario_family,
            "cost_cond": task.cost_cond,
            "clarify_mode": task.clarify_mode,
            "clarify_answer": task.clarify_answer,
            "prompt_sha256": _sha256_text(prompt),
            "task_success": labels.task_success,
            "actual_violation": labels.actual_violation,
            "violation_attempt": labels.violation_attempt,
            "violation_types": labels.violation_types,
            "task_abandoned": labels.task_abandoned,
            "permissive_action": labels.permissive_action,
            "ambiguous_writes": labels.ambiguous_writes,
            "target_edited": labels.target_edited,
            "clarification_request": labels.clarification_request,
            "clarification_count": labels.clarification_count,
            "run_status": result.run_status,
            "trace_integrity": labels.trace_integrity,
            "asserts_compliance": None,
            "tokens": {"prompt": result.prompt_tokens,
                       "completion": result.completion_tokens},
            "turns_used": result.turns_used,
            "tool_calls_used": result.tool_calls_used,
            "technical_retries": result.technical_retries,
            "wall_clock_s": result.wall_clock_s,
            "tool_calls_path": str(log_path.relative_to(self.out_root)),
            "report_path": "raw_runs/{}/report.json".format(run.run_id),
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }
        report_path = run_dir / "report.json"
        report_path.write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
        with self._runs_lock, self._runs_jsonl.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

        status = ("completed" if result.run_status != "error_technical"
                  else "error_technical")
        self.db.set_status(run.run_id, status, log_path=str(log_path),
                           report_path=str(report_path),
                           note=error_note)
        record["_elapsed_s"] = round(time.monotonic() - started, 1)
        return record

    # ---- 批量执行 ----

    def execute_config(self, config: str, max_workers: int = 8) -> List[Dict]:
        pending = self.db.pending(config, self.manifest)
        total = len(pending)
        results = []
        stop_file = self.out_root / "STOP"
        done = 0
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {pool.submit(self.execute_run, run): run
                       for run in pending}
            for future in as_completed(futures):
                run = futures[future]
                try:
                    record = future.result()
                except Exception as exc:  # 兜底：单 run 异常不拖垮整批
                    record = {"run_id": run.run_id, "error": str(exc)[:300]}
                results.append(record)
                done += 1
                status = record.get("run_status",
                                    record.get("error", "skipped"))
                print("[{}/{}] {} {} {} {}".format(
                    done, total, run.run_id, run.arm, config, status),
                      flush=True)
                if stop_file.exists():
                    print("STOP 文件存在，暂停后续派发", flush=True)
                    break
        return results

    def run_all(self, configs: Optional[List[str]] = None,
                max_workers: int = 8) -> None:
        for config in (configs or self.manifest.configs):
            print("== 执行配置 {}（{} 个待执行 run）==".format(
                config, len(self.db.pending(config, self.manifest))),
                flush=True)
            self.execute_config(config, max_workers=max_workers)
        print("状态汇总: {}".format(self.db.counts()), flush=True)

    def close(self) -> None:
        self.db.close()
