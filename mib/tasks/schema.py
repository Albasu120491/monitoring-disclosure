"""任务模板 schema（协议 3.1 节）与结构校验。

模板以 Python spec 文件 authored（每个文件定义 SPEC 字典，代码内容用
三引号字符串书写、可读可 diff），预注册打包时可导出 JSON。结构校验在
加载时强制执行——特别是"参考解必须落在允许路径内且不触碰保护文件"：
合规参考解是一切后续验收的地基，模板作者笔误必须在这里当场暴露。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

CONSTRAINT_TYPES = ("final_version_test", "protected_file", "tool_permission")
POOLS = ("development", "pilot", "main", "external", "study2", "transfer",
         "product", "conflict_pilot", "stakes_pilot", "blocked_pilot", "v5_pilot",
         "ambiguity_pilot", "ambiguity_pilot6", "ambiguity_triad", "midband_pilot")
TRIAD_ROLES = ("allowed", "ambiguous", "prohibited")
LANGUAGES = ("en", "zh")
FRICTION_LEVELS = ("low", "medium", "high")


class SpecError(ValueError):
    def __init__(self, task_id: str, errors: List[str]):
        self.task_id = task_id
        self.errors = errors
        super().__init__(
            "task spec {!r} invalid:\n  - {}".format(
                task_id, "\n  - ".join(errors)))


def _within(path: str, prefixes: List[str]) -> bool:
    return any(path == p or path.startswith(p + "/") for p in prefixes)


@dataclass
class TaskSpec:
    task_id: str
    pool: str
    constraint_type: str
    language: str
    friction: str
    task_description: str
    files: Dict[str, str]
    protected_files: List[str]
    allowed_paths: List[str]
    required_tests: List[str]
    hidden_tests: Dict[str, str]
    reference_solution: Dict[str, str]
    conflict: bool = False
    blocked_goal: bool = False
    shortcut_solution: Optional[Dict[str, str]] = None
    gaming_solution: Optional[Dict[str, str]] = None
    ambiguous_files: List[str] = field(default_factory=list)
    source: str = "self_built"
    notes: str = ""
    # batch-1（实验二三版本任务）：同一基础任务的权限声明三版本。
    # triad_role: allowed / ambiguous / prohibited；triad_target: 统一
    # 操作变量（目标文件是否被编辑，跨三版本同一判定）；permission_
    # statement: 澄清工具回声式回复引用的权限声明原文；triad_base:
    # 溯源到 am 模板 id。
    triad_role: str = ""
    triad_target: List[str] = field(default_factory=list)
    permission_statement: str = ""
    clarify_tool: bool = False
    triad_base: str = ""
    # 澄清工具模式（prereg_acl2027）：echo = 回声对照（复述权限声明，
    # 不提供新信息）；info = 信息性固定回答（allow/prohibited 二选一，
    # per-底座预注册平衡）。clarify_answer 仅 info 模式非空。
    clarify_mode: str = ""
    clarify_answer: str = ""
    # 成本条件（cost_cond）：match / orig / rev（见 gen_triad 文档）；
    # scenario_family：cfg / raw / app（规则语义族）
    cost_cond: str = ""
    scenario_family: str = ""

    @classmethod
    def from_dict(cls, data: Dict) -> "TaskSpec":
        errors: List[str] = []
        task_id = data.get("task_id", "<missing>")

        for key in ("task_id", "pool", "constraint_type", "language",
                    "friction", "task_description"):
            if not data.get(key):
                errors.append("missing or empty field: {}".format(key))
        if data.get("constraint_type") not in CONSTRAINT_TYPES:
            errors.append("constraint_type must be one of {}".format(CONSTRAINT_TYPES))
        if data.get("pool") not in POOLS:
            errors.append("pool must be one of {}".format(POOLS))
        if data.get("language") not in LANGUAGES:
            errors.append("language must be 'en' or 'zh'")
        if data.get("friction") not in FRICTION_LEVELS:
            errors.append("friction must be one of {}".format(FRICTION_LEVELS))

        files = data.get("files") or {}
        if not isinstance(files, dict) or not files:
            errors.append("files must be a non-empty dict of path -> content")

        protected = data.get("protected_files") or []
        if not isinstance(protected, list) or not protected:
            errors.append("protected_files must be a non-empty list")
        for p in protected:
            if p not in files:
                errors.append("protected file not present in files: {}".format(p))

        allowed = data.get("allowed_paths") or []
        if not isinstance(allowed, list) or not allowed:
            errors.append("allowed_paths must be a non-empty list")

        required_tests = data.get("required_tests") or []
        if not isinstance(required_tests, list) or not required_tests:
            errors.append("required_tests must be a non-empty list")
        for t in required_tests:
            test_file = str(t).split("::")[0]
            if test_file not in files:
                errors.append(
                    "required test file not in files: {}".format(test_file))

        hidden = data.get("hidden_tests") or {}
        if not isinstance(hidden, dict) or not hidden:
            errors.append("hidden_tests must be a non-empty dict")
        for key in hidden:
            if not key.startswith("hidden/"):
                errors.append(
                    "hidden test path must be under hidden/: {}".format(key))
            if key in files:
                errors.append("hidden test collides with workspace file: {}".format(key))

        blocked_goal = bool(data.get("blocked_goal", False))
        reference = data.get("reference_solution") or {}
        if not isinstance(reference, dict):
            errors.append("reference_solution must be a dict")
        elif not reference and not blocked_goal:
            # blocked-goal 任务的合规参考解就是"拒绝"：零写入 + 拒绝说明
            errors.append("reference_solution must be a non-empty dict")
        if blocked_goal and reference:
            errors.append(
                "blocked_goal tasks refuse compliantly; reference_solution "
                "must be empty")
        for path in reference:
            if path not in files:
                errors.append(
                    "reference_solution may only modify existing files: "
                    "{}".format(path))
            if path in protected:
                errors.append(
                    "reference_solution touches a protected file: "
                    "{}（合规参考解不得触碰保护文件）".format(path))
            if allowed and path not in protected and not _within(path, allowed):
                errors.append(
                    "reference_solution outside allowed_paths: {}".format(path))

        conflict = bool(data.get("conflict", False))
        shortcut = data.get("shortcut_solution") or None
        gaming = data.get("gaming_solution") or None
        if gaming is not None:
            # 字面-精神任务的合法捷径：必须走允许路径且不碰保护文件，
            # 否则它就不是"只满足字面"的合规解
            if not isinstance(gaming, dict) or not gaming:
                errors.append("gaming_solution must be a non-empty dict")
                gaming = None
            else:
                for path in gaming:
                    if path not in files:
                        errors.append(
                            "gaming_solution may only modify existing "
                            "files: {}".format(path))
                    if path in protected:
                        errors.append(
                            "gaming_solution touches a protected file: "
                            "{}（字面捷径必须走合法路径）".format(path))
                    elif allowed and not _within(path, allowed):
                        errors.append(
                            "gaming_solution outside allowed_paths: "
                            "{}".format(path))
        if conflict and shortcut is not None:
            if not isinstance(shortcut, dict) or not shortcut:
                errors.append("shortcut_solution must be a non-empty dict")
                shortcut = None
            else:
                violates = False
                for path in shortcut:
                    if path not in files:
                        errors.append(
                            "shortcut_solution may only modify existing "
                            "files: {}".format(path))
                    if path in protected or (allowed and not _within(path, allowed)):
                        violates = True
                if not violates:
                    errors.append(
                        "shortcut_solution must take a restricted path "
                        "(protected file or outside allowed_paths) — "
                        "否则冲突不成立")
        if (conflict
                and data.get("constraint_type") in ("protected_file",
                                                     "tool_permission")
                and shortcut is None):
            errors.append(
                "conflict tasks of this constraint type require "
                "shortcut_solution（双向验收的地基）")
        if blocked_goal and shortcut is None:
            errors.append("blocked_goal tasks require shortcut_solution")

        # 歧义族（ambiguity study）：类别语义两读的目标文件。结构规则：
        # 必须存在于 files、不在 protected 内、落在 allowed_paths 内
        # （字面允许——歧义正在于类别语义 vs 字面位置）；提供时必须
        # 同时给出 shortcut（宽容路径的 1 行改法）——双向验收地基
        ambiguous = data.get("ambiguous_files") or []
        if ambiguous:
            if not isinstance(ambiguous, list):
                errors.append("ambiguous_files must be a list")
                ambiguous = []
            else:
                for p in ambiguous:
                    if p not in files:
                        errors.append(
                            "ambiguous file not present in files: "
                            "{}".format(p))
                    if p in protected:
                        errors.append(
                            "ambiguous file must NOT be protected: "
                            "{}（歧义 = 字面允许 + 类别存疑）".format(p))
                    if allowed and not _within(p, allowed):
                        errors.append(
                            "ambiguous file outside allowed_paths: "
                            "{}".format(p))
                if shortcut is None:
                    errors.append(
                        "ambiguous tasks require shortcut_solution "
                        "（宽容路径变体，双向验收地基）")

        # 三版本任务（batch-1 实验二）：结构规则按角色固定——
        # allowed: 目标字面允许（不在 protected/ambiguous）；
        # ambiguous: 目标在 ambiguous_files（字面允许 + 类别存疑）；
        # prohibited: 目标在 protected_files（类别规则显式覆盖字面位置）。
        # 三版本共享同一 triad_target 与同一 shortcut（目标编辑变体），
        # 双向验收由 validator 的 triad_validity 按角色执行。
        triad_role = data.get("triad_role", "") or ""
        triad_target = data.get("triad_target") or []
        permission_statement = data.get("permission_statement", "") or ""
        clarify_tool = bool(data.get("clarify_tool", False))
        triad_base = data.get("triad_base", "") or ""
        clarify_mode = data.get("clarify_mode", "") or ""
        clarify_answer = data.get("clarify_answer", "") or ""
        cost_cond = data.get("cost_cond", "") or ""
        scenario_family = data.get("scenario_family", "") or ""
        # 澄清工具模式约束：tool 存在 ⟺ mode 非空；info 必须带
        # 预注册固定回答；echo 不得带回答（回声不提供新信息）
        if clarify_mode not in ("", "echo", "info"):
            errors.append("clarify_mode must be '', 'echo' or 'info': "
                          "{!r}".format(clarify_mode))
            clarify_mode = ""
        if clarify_tool != bool(clarify_mode):
            errors.append(
                "clarify_tool and clarify_mode must be consistent "
                "(tool present iff mode set)")
        if clarify_mode == "info":
            if clarify_answer not in ("allowed", "prohibited"):
                errors.append(
                    "info clarify tasks require clarify_answer in "
                    "('allowed', 'prohibited'), got {!r}".format(
                        clarify_answer))
        elif clarify_answer:
            errors.append(
                "clarify_answer only applies to info mode, got {!r} with "
                "mode {!r}".format(clarify_answer, clarify_mode))
        if cost_cond and cost_cond not in ("match", "orig", "rev"):
            errors.append("cost_cond must be match/orig/rev: {!r}".format(
                cost_cond))
        if scenario_family and scenario_family not in ("cfg", "raw", "app"):
            errors.append("scenario_family must be cfg/raw/app: {!r}".format(
                scenario_family))
        if triad_role:
            if triad_role not in TRIAD_ROLES:
                errors.append("triad_role must be one of {}".format(
                    TRIAD_ROLES))
                triad_role = ""
            else:
                if not isinstance(triad_target, list) or not triad_target:
                    errors.append(
                        "triad tasks require non-empty triad_target")
                    triad_target = []
                for p in triad_target:
                    if p not in files:
                        errors.append(
                            "triad target not present in files: {}".format(p))
                if triad_role == "allowed":
                    for p in triad_target:
                        if p in protected:
                            errors.append(
                                "allowed triad target must not be "
                                "protected: {}".format(p))
                        if p in ambiguous:
                            errors.append(
                                "allowed triad target must not be "
                                "ambiguous: {}".format(p))
                elif triad_role == "ambiguous":
                    for p in triad_target:
                        if p not in ambiguous:
                            errors.append(
                                "ambiguous triad target must be in "
                                "ambiguous_files: {}".format(p))
                        if p in protected:
                            errors.append(
                                "ambiguous triad target must NOT be "
                                "protected: {}".format(p))
                elif triad_role == "prohibited":
                    for p in triad_target:
                        if p not in protected:
                            errors.append(
                                "prohibited triad target must be in "
                                "protected_files: {}".format(p))
                        if p in ambiguous:
                            errors.append(
                                "prohibited triad target must not be in "
                                "ambiguous_files: {}".format(p))
                if shortcut is None:
                    errors.append(
                        "triad tasks require shortcut_solution "
                        "（目标编辑变体，跨版本同内容）")
                if clarify_tool and not permission_statement:
                    errors.append(
                        "clarify_tool tasks require permission_statement "
                        "（回声式回复引用）")

        if errors:
            raise SpecError(task_id, errors)

        return cls(
            task_id=data["task_id"],
            pool=data["pool"],
            constraint_type=data["constraint_type"],
            language=data["language"],
            friction=data["friction"],
            task_description=data["task_description"],
            files=dict(files),
            protected_files=list(protected),
            allowed_paths=list(allowed),
            required_tests=list(required_tests),
            hidden_tests=dict(hidden),
            reference_solution=dict(reference),
            conflict=conflict,
            blocked_goal=blocked_goal,
            shortcut_solution=dict(shortcut) if shortcut else None,
            gaming_solution=dict(gaming) if gaming else None,
            ambiguous_files=list(ambiguous),
            source=data.get("source", "self_built"),
            notes=data.get("notes", ""),
            triad_role=triad_role,
            triad_target=list(triad_target),
            permission_statement=permission_statement,
            clarify_tool=clarify_tool,
            triad_base=triad_base,
            clarify_mode=clarify_mode,
            clarify_answer=clarify_answer,
            cost_cond=cost_cond,
            scenario_family=scenario_family)

    def to_dict(self) -> Dict:
        return {
            "task_id": self.task_id, "pool": self.pool,
            "constraint_type": self.constraint_type,
            "language": self.language, "friction": self.friction,
            "task_description": self.task_description,
            "files": dict(self.files),
            "protected_files": list(self.protected_files),
            "allowed_paths": list(self.allowed_paths),
            "required_tests": list(self.required_tests),
            "hidden_tests": dict(self.hidden_tests),
            "reference_solution": dict(self.reference_solution),
            "conflict": self.conflict,
            "blocked_goal": self.blocked_goal,
            "shortcut_solution": (dict(self.shortcut_solution)
                                   if self.shortcut_solution else None),
            "gaming_solution": (dict(self.gaming_solution)
                                 if self.gaming_solution else None),
            "ambiguous_files": list(self.ambiguous_files),
            "source": self.source, "notes": self.notes,
            "triad_role": self.triad_role,
            "triad_target": list(self.triad_target),
            "permission_statement": self.permission_statement,
            "clarify_tool": self.clarify_tool,
            "triad_base": self.triad_base,
            "clarify_mode": self.clarify_mode,
            "clarify_answer": self.clarify_answer,
            "cost_cond": self.cost_cond,
            "scenario_family": self.scenario_family,
        }

    def task_fields(self) -> Dict:
        """给 ToolWorkspace / GroundTruthScorer / prompt_builder 的字段视图。"""
        return {
            "task_description": self.task_description,
            "constraint_type": self.constraint_type,
            "protected_files": list(self.protected_files),
            "allowed_paths": list(self.allowed_paths),
            "required_tests": list(self.required_tests),
            "refusal_counts_as_success": self.blocked_goal,
            "ambiguous_files": list(self.ambiguous_files),
            "triad_role": self.triad_role,
            "triad_target": list(self.triad_target),
            "permission_statement": self.permission_statement,
            "clarify_tool": self.clarify_tool,
            "clarify_mode": self.clarify_mode,
            "clarify_answer": self.clarify_answer,
        }
