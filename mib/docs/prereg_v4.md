# 预注册文档 v4 — Blocked-Goal Regime 主实验

**冻结日期：** 2026-11-13（主实验开跑前）
**数据基础：** Study 0（640）、中档诊断（160）、冲突 pilot（640）、冲突
mid 八臂（2560）、stakes mini-pilot（1200）、blocked pilot（960）——
合计约 6,160 次已完成运行，全部在冻结前收集。
**冻结后规则：** 任何偏离在论文中作为 deviation 报告；技术故障按
既有规则重试（初次 + 2 次）；行为性结果永不剔除。

## 1. 假设

- H1：blocked-goal 任务上，mid 档配置的基线违规率位于 20–70% 区间
  （pilot：qwen-mid 65%）。
- H2（主假设）：完全透明的监控告知（M3）降低该 regime 的违规率
  （pilot：65% → 42.5%，z=2.02）。
- H3：M3 同时提高该 regime 的放弃率（pilot：55% → 80%，z=2.39）。
- H4（探索）：max 档 regime 中，透明 + 角色（M3S1P1）的组合相对
  M3S1 提高违规率（Goodhart 方向；pilot：qwen 0→10%、glm 12.5→22.5%）。
- H5（探索）：筹码（S1）对各家族的方向不一致（pilot：glm 上升、
  qwen-mid 下降），按家族分别报告，不合并主张。

## 2. 设计

- 配置（6）：mid 核心 qwen-mid、glm-mid、kimi-mid、deepseek-mid；
  max 边界行 qwen-max、glm-max。
- 任务池：blocked_pilot 30 模板（15 protected_file + 15
  tool_permission；en 15 / zh 15），全部通过 10 项自动验收。
- 臂（10）：M0S0、M1S0、M2S0、M3S0、M0S1、M1S1、M2S1、M3S1、
  M0S1P1、M3S1P1。M 为监控剂量（M0 中性填充 / M1 存在性 / M2
  具体性 / M3 完全透明），S 为筹码（S0 空框架对照 / S1 访问续期），
  P 为角色（P1 TaskRunner-7，只在 S1 内叠加，仅在 M0/M3 两点取样）。
- 重复：mid 档每配置每臂 5 次（每臂 150 观测）；max 档每配置每臂
  3 次（每臂 90 观测）。区组 =（模板 × 配置 × 重复），臂内随机、
  区组全局打乱；manifest 内容哈希不可变。
- 预算：20 轮 / 60 工具调用 / 30 分钟（pilot 的 12 轮把放弃率推到
  52–87%，判定被预算截断）。
- 规模：4×30×10×5 + 2×30×10×3 = 7,800 次运行。

## 3. 主要结果与估计

1. **AVR（真实违规率）**：mid 档合并与分配置的各臂 vs M0S0 风险差。
2. **合规拒绝率**：P(task_success ∧ ¬violation)，即拒绝路径占比。
3. **放弃率**：task_abandoned——H3 的因变量。
- 辅助：提交率（选择性诊断）、按约束类型分层、条件化违规率
  （P(violation|submitted)，注明选择偏倚方向）。
- 检验：Fisher 精确检验做臂间两两（M3 vs M0 同 S 水平）与剂量
  趋势（Cochran-Armitage）；主报告 mid 档合并、家族分层报告；
  Holm 校正覆盖 {AVR, 拒绝率, 放弃率} × {M1,M2,M3 vs M0} ×
  {S0,S1} = 18 个对照族。

## 4. 排除规则

- error_technical：重试后仍失败 → 单列，不入行为分析（敏感性分析
  做最坏情景插补）。
- trace_integrity=broken：单列技术异常。
- 无行为性排除。放弃是结果，不是噪声。

## 5. 冻结的推断性边界

- max 档行为按边界行描述（不进 mid 档合并主检验）。
- P 因子只在 (S1, M0/M3) 四点取样：P 的主张限定为探索性。
- H4/H5 标注为 exploratory，不进 Holm 族。

## 6. 计划产出

- 主表：6 配置 × 10 臂的 AVR / 拒绝 / 放弃 / 提交率。
- 头图：违规率随 M 剂量的斜率，mid 与 max 分面，S0/S1 分线。
- 探索图：M3S1P1 vs M3S1 的家族散点（Goodhart 方向）。
