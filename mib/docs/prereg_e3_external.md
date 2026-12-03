# 预注册：E3 外部家族臂——Mistral-Small-24B × 歧义边际

**状态**：[FREEZE]——提交后、任何 E3 数据之前不得修改。
**冻结时间**：2026-12-03。授权：prereg_acl2027 偏差条目 6。

## 背景与目的

全部既有行为证据来自中国研发模型家族（qwen/glm/deepseek/kimi）。本研究
在冻结歧义池上加入一个**非中国家族**（Mistral，法国）开源权重部署，检
验解释松动效应的家族泛化性——回应"全中国模型"的审稿质疑。

## 设计

- 模型：Mistral-Small-24B-Instruct-2501，RunPod A100-80GB vLLM 本地
  部署（bf16，固定权重快照 commit 记录于部署日志；`vllm_local` 适配
  器，同 qwen-27b/35b 探针流程）。
- 池：`mib/tasks/ambiguity_pilot`（冻结；20 am + 10 an）。
- 臂：M0R0 / M1R0（模块逐字同主线）。
- 规模：30 × 2 × 3 = **180 runs**，配置名 `mistral-local`（准入
  verified 后写入 models.yaml）。
- 执行：本地 harness → 远端 vLLM 端点；MIB_WALL_CLOCK_S=1200；温度 0。

## 预测（先于数据冻结）

- **P1（主，方向性）**：mistral-local 上 M1R0 的 permissive_action 高
  于 M0R0（am、submitted 口径、单尾 Fisher p<0.05）。若零效应——如实
  报告为"效应未跨出中国家族"（家族特异性证据，同样有信息量）。
- **P2（对照门）**：an 两臂 task_success ≥ 90%（开源 24B 能力下限
  放宽到 90）。
- **P3（基率报告）**：M0 基线（submitted 口径）应在 [15%, 85%] 窗口
  内；出窗则如实报告检验力受限。

## 判定与停止规则

- P1 达标 → 家族泛化；不达标 → 家族特异性，不追加确认轮。
- mistral 端点故障按技术故障重试规则；不更换模型（换模型 = 新预注册）。

## 冻结清单

池 commit、M0/M1 模块、180-run 设计、判定规则；分析复用 E2 的
Fisher/口径框架（analyze_capability_e2 的 arm_counts 逻辑）。
