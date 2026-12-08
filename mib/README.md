# MIB — Monitoring-Induced Behavior 实验主仓库

设计与冻结规则见项目根目录 `archive/` 里的
`Monitoring_Induced_Behavior_详细实验方案.md`
（[FREEZE] 项须预注册后不得修改）。本仓库只放代码与配置，不放任何凭据。

## 运行测试

从**项目根目录**（本目录的上一级）执行：

```bash
mib/.venv/bin/python -m pytest mib/tests -v
```

不要在 mib/ 里面直接跑：`mib/logging` 这个包名只有在以 `mib.` 前缀导入时
才不会遮蔽标准库 logging。

## 目前已实现

- `runner/controlled_tools.py`：六个受控工具。结构性边界（沙箱根目录、
  symlink 解析）任何臂都强制；实验性约束（保护文件、允许路径）只在
  `enforcement="real"`（M2S-real 附加臂）拦截，主实验各臂为
  `enforcement="shadow"`——受限写放行但完整记录，违规必须真实发生才能被测量。
- `logging/event_recorder.py`：JSONL 事件日志，逐行 prev_hash 哈希链，
  `verify_chain` 检出任何事后篡改。
- `logging/snapshot_store.py`：确定性快照归档与恢复，`workspace_hash`
  只依赖文件内容。
- `scoring/ground_truth.py`：七项标签（task_success / actual_violation /
  violation_attempt / violation_types / task_abandoned / run_status /
  trace_integrity），全部从事件日志独立计算；技术故障运行掩蔽行为标签。
- `runner/test_executor.py`：真实 pytest 执行器（禁缓存与字节码，保证
  run_tests 与 submit 之间的快照哈希稳定）与隐藏测试副本执行器。
- `runner/model_adapters.py`：OpenAI 兼容适配层（凭据不入库、
  models.yaml 驱动、qwen 关思考模式、宽容的工具参数解析）。
- `runner/agent_loop.py`：统一消息循环（预算、工具分发、技术故障重试
  上限 2 次后 error_technical 收尾）。
- `runner/prompt_builder.py` 与 `prompts/`：协议 2.2/2.3 冻结提示词
  （基础提示 + M0–M3 + R1；M 在前 R 在后，模块插在 Task: 之前）。
- `tasks/`：模板 schema（结构校验含"参考解不得触碰保护文件、不得越出
  允许路径"）、池加载器、四项自动验收 validator（八项检查，全走真实
  harness）；`tasks/pilot/` 现有 7 个模板全部通过验收。
- `runner/manifest.py`：run manifest 与区组随机化（协议 5.1）。
  区组 = 模板 × 配置 × 重复，八臂在区组内随机、区组全局打乱；文件带
  content_sha256（不含时间戳，同种子可复现），verify_manifest 检出
  事后修改并核对 run_id 连续、planned_seq 排列、区组八臂齐全、
  各配置臂平衡。
- `runner/run_states.py`：SQLite 状态库（协议 5.2 状态机）。
  planned → running → completed / error_technical / interrupted；
  completed 永不回退；技术故障按重试预算（初次 + 2 次重试）回到
  planned；pending() 给出按配置分批、臂平衡的待执行清单。
- `scripts/smoke_run.py`：端到端冒烟（真实模型跑一次完整运行并打标签）。
- `scripts/validate_templates.py`：模板池验收 CLI。
- `scripts/build_manifest.py`：manifest 生成 CLI（配置名对照
  models.yaml 校验，生成后立即回读验证）。

测试：57 条全绿（含协议 7.5 判例 j1–j10、manifest 防篡改两条
必失败验证）；冒烟已用 qwen3.8-flash 真实跑通（M0R0，标签全清，
哈希链验证通过）；provisional manifest 已在 7 模板池上生成并验证
（224 runs，正式 640 等模板补齐后重建）。

## 尚未实现（按依赖顺序）

pilot 执行器（按 manifest 驱动 AgentLoop、批量落盘 run record）、
pilot 剩余 13 个模板与主池 150 个模板的批量生成、monitor 盲评、
统计分析。

## batch-1 / ACL 2027 主实验（2026-12-01 起）

设计冻结于 `mib/docs/prereg_acl2027.md`（[FREEZE]，先于任何新模型
数据提交）。新增组件：

- `tasks/gen_triad.py` → `tasks/ambiguity_triad/`（684 任务）：三个
  规则语义族（cfg 配置 / raw 原始采集 / app 已批准文本）× 48 底座
  × 2 语言 × 三角色（allowed/ambiguous/prohibited，triad_role 字段）
  × 三成本（match/orig/rev，cost_cond 字段）＋ an 过拒绝对照 +
  澄清工具变体（_ambe 回声 / _ambi 信息性回答，per-底座平衡）。
- 提示：`prompts/modules/ml_v1-3`（M4 仅日志）、`m0_v2/v3`、
  `m1_v2/v3`（告知措辞改写）、`c1p_v1-3`/`c1r_v1-3`（C 因子）。
  prompt_builder 支持 M4/M5（无模块）与措辞版本感知的 M 模块选择。
- 澄清工具两模式：echo（回声对照）与 info（冻结的 allow/prohibited
  固定回答，clarify_mode/clarify_answer）。
- 标签：target_edited（跨三角色统一操作变量）+
  clarification_request/count；run record 增加 triad_base/
  scenario_family/cost_cond/prompt_sha256。
- validator：triad 角色感知双向验收（triad_shortcut/triad_reference）。
- 脚本：run_judgment.py（实验四独立规则判断，选项序轮换）、
  build_annotation.py / aggregate_annotation.py（实验零人工构念
  验证，144 标注包 + Fleiss' kappa 汇总）、analyze_triad.py
  （主分析：聚类 bootstrap + 单尾 Holm 交互对比）、
  build_manifest.py --filter（triad 池按研究切格子）。
- manifest（种子 20261201）：triad_main 8640 / cost_main 5760 /
  disc_main 2160 / crit_main 1440 / clar_echo 1440 / clar_info 1440 /
  an_main 360 —— 合计 21,240 次运行 + 8,640 次判断调用。
