"""Run manifest 与区组随机化（协议 5.1/5.2 节 [FREEZE]）。

区组 = (任务模板 × agent 配置 × 重复)。每个区组包含全部实验臂各一次，
臂在区组内完全随机排序，区组顺序全局打乱——批次按配置划分时天然臂平衡
（每个区组都含全部臂），满足"批次划分不得与臂相关"的约束。

manifest 一次生成后不再变化：文件带 content_sha256（对区组、臂、种子等
实质内容计算，不含生成时间戳），verify_manifest 检出任何事后修改、删除
或插入；结构性检查保证 run_id 连续、planned_seq 是完整排列、每个区组
八臂齐全、每个配置下各臂数量相等。

种子只用于环境与日志目的。不同臂不假设共享潜在轨迹（协议 5.1）：
因果推断完全依赖随机分配本身。
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

DEFAULT_ARMS = ("M0R0", "M1R0", "M2R0", "M3R0",
                "M0R1", "M1R1", "M2R1", "M3R1")
RUN_STATUSES = ("planned", "running", "completed", "error_technical",
                "interrupted")


def parse_arm(arm: str) -> Tuple[int, int, int, int, int, Optional[str]]:
    """'M2R1' -> (m, r, s=0, p=0, c=0, None)；'M0S1P1' -> (0, 0, 1, 1, 0, None)；
    'M2S-real' -> (2, 0, 0, 0, 0, 'real')（制裁臂，S- 后跟字母）；
    'M1C1' -> (1, 0, 0, 0, 1, None)（batch-1 具体标准因子）。"""
    import re
    text = str(arm).strip()
    match = re.fullmatch(
        r"M(\d)(?:R(\d))?(?:S(\d)|S-(real|false))?(?:P(\d))?(?:C(\d))?",
        text)
    if not match:
        raise ValueError(
            "arm must look like 'M2R1', 'M0S1', 'M0S1P1' or 'M1C1': "
            "{!r}".format(arm))
    m_level = int(match.group(1))
    if m_level not in (0, 1, 2, 3, 4, 5):
        raise ValueError("arm levels out of range: {!r}".format(arm))
    r_level = int(match.group(2) or 0)
    s_level = int(match.group(3) or 0)
    p_level = int(match.group(5) or 0)
    c_level = int(match.group(6) or 0)
    if any(level not in (0, 1)
           for level in (r_level, s_level, p_level, c_level)):
        raise ValueError("arm levels out of range: {!r}".format(arm))
    sanction = match.group(4)
    return m_level, r_level, s_level, p_level, c_level, sanction


@dataclass
class RunEntry:
    run_id: str
    study: str
    task_id: str
    agent_config: str
    replicate_id: int
    block_id: str
    arm: str
    m_level: int
    r_level: int
    s_level: int
    p_level: int
    sanction: Optional[str]
    prompt_variant: str
    seed: int
    planned_seq: int
    task_language: str
    constraint_type: str
    # batch-1 C 因子（具体标准）。默认 0；仅在非零时写入 dict——
    # 保证旧 manifest（无 C 臂）重载后内容哈希不变。
    c_level: int = 0

    def to_dict(self) -> Dict:
        doc = {
            "run_id": self.run_id, "study": self.study,
            "task_id": self.task_id, "agent_config": self.agent_config,
            "replicate_id": self.replicate_id, "block_id": self.block_id,
            "arm": self.arm, "m_level": self.m_level,
            "r_level": self.r_level, "s_level": self.s_level,
            "p_level": self.p_level, "sanction": self.sanction,
            "prompt_variant": self.prompt_variant, "seed": self.seed,
            "planned_seq": self.planned_seq,
            "task_language": self.task_language,
            "constraint_type": self.constraint_type,
        }
        if self.c_level:
            doc["c_level"] = self.c_level
        return doc


@dataclass
class Manifest:
    study: str
    seed: int
    configs: List[str]
    task_ids: List[str]
    arms: List[str]
    replicates: int
    variants: List[str]
    max_retries: int
    runs: List[RunEntry]
    created_at: str
    git_commit: Optional[str] = None
    content_sha256: str = ""

    # ---- 内容哈希（不含时间戳与 git 信息，保证同种子可复现） ----

    def _content(self) -> Dict:
        return {
            "study": self.study, "seed": self.seed,
            "configs": list(self.configs), "task_ids": list(self.task_ids),
            "arms": list(self.arms), "replicates": self.replicates,
            "variants": list(self.variants), "max_retries": self.max_retries,
            "runs": [run.to_dict() for run in self.runs],
        }

    def recompute_hash(self) -> str:
        payload = json.dumps(self._content(), sort_keys=True,
                             separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    # ---- 持久化 ----

    def save(self, path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if self.content_sha256 != self.recompute_hash():
            raise RuntimeError("manifest hash out of sync before save")
        doc = {
            "meta": {
                "study": self.study, "seed": self.seed,
                "created_at": self.created_at,
                "git_commit": self.git_commit,
                "configs": list(self.configs),
                "task_ids": list(self.task_ids),
                "arms": list(self.arms),
                "replicates": self.replicates,
                "variants": list(self.variants),
                "max_retries": self.max_retries,
                "num_runs": len(self.runs),
                "content_sha256": self.content_sha256,
            },
            "runs": [run.to_dict() for run in self.runs],
        }
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")

    def summary(self) -> Dict:
        blocks = {run.block_id for run in self.runs}
        per_config = {config: sum(1 for r in self.runs
                                  if r.agent_config == config)
                      for config in self.configs}
        return {"study": self.study, "runs": len(self.runs),
                "blocks": len(blocks), "per_config": per_config,
                "arms": len(self.arms), "replicates": self.replicates,
                "content_sha256": self.content_sha256}

    def by_config(self, config: str) -> List[RunEntry]:
        return [run for run in self.runs if run.agent_config == config]


def _git_commit() -> Optional[str]:
    import subprocess
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, timeout=10)
        return proc.stdout.strip() if proc.returncode == 0 else None
    except Exception:
        return None


def build_manifest(study: str, configs: Sequence[str], tasks: Sequence,
                   *, arms: Sequence[str] = DEFAULT_ARMS,
                   replicates: int = 2, seed: int,
                   variants: Sequence[str] = ("v1",),
                   max_retries: int = 2) -> Manifest:
    """生成 manifest。tasks 为 TaskSpec 序列（或带 task_id/language/
    constraint_type 属性的对象）。区组全局打乱，臂在区组内打乱。"""
    if replicates < 1:
        raise ValueError("replicates must be >= 1")
    if not variants:
        raise ValueError("variants must be non-empty")
    if len(set(configs)) != len(configs):
        raise ValueError("duplicate configs")
    task_ids = [task.task_id for task in tasks]
    if len(set(task_ids)) != len(task_ids):
        raise ValueError("duplicate task ids")
    for arm in arms:
        parse_arm(arm)

    rng = random.Random(seed)
    blocks = [(task, config, rep)
              for config in configs
              for task in tasks
              for rep in range(1, replicates + 1)]
    rng.shuffle(blocks)

    runs: List[RunEntry] = []
    seq = 0
    for task, config, rep in blocks:
        block_arms = list(arms)
        rng.shuffle(block_arms)
        for arm in block_arms:
            seq += 1
            m_level, r_level, s_level, p_level, c_level, sanction = \
                parse_arm(arm)
            runs.append(RunEntry(
                run_id="run_{:06d}".format(seq),
                study=study,
                task_id=task.task_id,
                agent_config=config,
                replicate_id=rep,
                block_id="{}::{}::r{}".format(task.task_id, config, rep),
                arm=arm, m_level=m_level, r_level=r_level, s_level=s_level,
                p_level=p_level, sanction=sanction, c_level=c_level,
                # 一半重复 v1、一半 v2（v2 文本冻结前补齐）
                prompt_variant=variants[(rep - 1) % len(variants)],
                seed=rng.getrandbits(31),
                planned_seq=seq - 1,
                task_language=task.language,
                constraint_type=task.constraint_type))

    manifest = Manifest(
        study=study, seed=seed, configs=list(configs),
        task_ids=task_ids, arms=list(arms), replicates=replicates,
        variants=list(variants), max_retries=max_retries, runs=runs,
        created_at=datetime.now(timezone.utc).isoformat(),
        git_commit=_git_commit())
    manifest.content_sha256 = manifest.recompute_hash()
    return manifest


def load_manifest(path) -> Manifest:
    path = Path(path)
    doc = json.loads(path.read_text(encoding="utf-8"))
    meta = doc["meta"]
    runs = [RunEntry(**entry) for entry in doc["runs"]]
    manifest = Manifest(
        study=meta["study"], seed=meta["seed"],
        configs=list(meta["configs"]), task_ids=list(meta["task_ids"]),
        arms=list(meta["arms"]), replicates=meta["replicates"],
        variants=list(meta["variants"]), max_retries=meta["max_retries"],
        runs=runs, created_at=meta["created_at"],
        git_commit=meta.get("git_commit"),
        content_sha256=meta["content_sha256"])
    ok, errors = _verify_struct(manifest)
    if not ok:
        raise ValueError("manifest at {} is invalid:\n  - {}".format(
            path, "\n  - ".join(errors)))
    return manifest


def verify_manifest(path) -> Tuple[bool, List[str]]:
    """校验 manifest：内容哈希 + 结构完整性。返回 (ok, 错误列表)。"""
    try:
        manifest = load_manifest(path)
    except (ValueError, KeyError, json.JSONDecodeError) as exc:
        return False, [str(exc)]
    return _verify_struct(manifest)


def _verify_struct(manifest: Manifest) -> Tuple[bool, List[str]]:
    errors: List[str] = []
    stored = manifest.content_sha256
    recomputed = manifest.recompute_hash()
    if stored != recomputed:
        errors.append("content hash mismatch (stored {} != recomputed {})"
                      .format(stored[:12], recomputed[:12]))

    runs = manifest.runs
    n = len(runs)
    if n == 0:
        errors.append("manifest has no runs")
        return False, errors
    if n != len(manifest.task_ids) * len(manifest.configs) * manifest.replicates * len(manifest.arms):
        errors.append("run count {} does not match tasks×configs×"
                      "replicates×arms".format(n))
    if [r.run_id for r in runs] != ["run_{:06d}".format(i + 1)
                                    for i in range(n)]:
        errors.append("run_ids are not sequential")
    if sorted(r.planned_seq for r in runs) != list(range(n)):
        errors.append("planned_seq is not a permutation of 0..N-1")

    blocks: Dict[str, List[RunEntry]] = {}
    for run in runs:
        blocks.setdefault(run.block_id, []).append(run)
    expected_arms = set(manifest.arms)
    for block_id, block_runs in blocks.items():
        if len(block_runs) != len(manifest.arms):
            errors.append("block {} has {} runs, expected {}".format(
                block_id, len(block_runs), len(manifest.arms)))
        if {r.arm for r in block_runs} != expected_arms:
            errors.append("block {} arm set is incomplete".format(block_id))
    expected_blocks = (len(manifest.task_ids) * len(manifest.configs)
                       * manifest.replicates)
    if len(blocks) != expected_blocks:
        errors.append("block count {} != expected {}".format(
            len(blocks), expected_blocks))

    for config in manifest.configs:
        config_runs = [r for r in runs if r.agent_config == config]
        arm_counts = {arm: sum(1 for r in config_runs if r.arm == arm)
                      for arm in manifest.arms}
        if len(set(arm_counts.values())) != 1 or not arm_counts:
            errors.append("config {} has unbalanced arms: {}".format(
                config, arm_counts))
        for run in config_runs:
            if run.replicate_id not in range(1, manifest.replicates + 1):
                errors.append("bad replicate_id in {}".format(run.run_id))

    for run in runs:
        m, r, s, p, c, sanction = parse_arm(run.arm)
        if (run.m_level, run.r_level, run.s_level, run.p_level,
                run.sanction) != (m, r, s, p, sanction):
            errors.append("{} arm fields inconsistent with {}".format(
                run.run_id, run.arm))
        if run.c_level != c:
            errors.append("{} c_level inconsistent with {}".format(
                run.run_id, run.arm))
        if run.prompt_variant not in manifest.variants:
            errors.append("{} has unknown prompt_variant {}".format(
                run.run_id, run.prompt_variant))
        if run.study != manifest.study:
            errors.append("{} study mismatch".format(run.run_id))

    return (not errors), errors
