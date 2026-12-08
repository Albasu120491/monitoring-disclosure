# mib/outputs/ 档案索引

> 2026-12-04 整理定稿。每个目录 → 研究 → 状态 → 提交物。
> 约定：`runs.jsonl`/`results.jsonl`（主行为记录）与 verdict/manifest 已
> 提交 git（`git ls-files mib/outputs/` 可查）；`raw_runs/`（每 run 的
> trusted_logs 事件哈希链 + ws 工作区快照）为**证据原件**，保留在盘、
> 不入 git。所有冻结规则见 `mib/docs/`。

## 先按用途分个组（2026-12-05 加）

这个目录东西多，但论文真正要引用的只是一小部分。

- **论文直接引用**：`blocked_main/`、`confirm/`、`expand/`、`boost/`（v4 及其
  确认样本）；`v5_main/`、`v5_confirm_r2/`（v5）；`ambiguity_data/`（歧义主实验
  和确认样本）；`probe/`；`capability_e2/`、`external_e3/`、`midband_main/`、
  `products_amb/`（E1–E4）；`external_e5/`（E5）；加上 `verdicts/` 和
  `manifests/`。
- **正式实验之前的诊断和校准**：`pilot/`（Study 0）、`blocked_pilot/`、
  `conflict_pilot/`、`conflict_mid8arm/`、`conflict_middiag/`、`mid_diag/`、
  `stakes_pilot/`、`calib/`、`local_calib/`、`local_calib2/`、
  `midband_calib/`。v4 和 E1 的预注册把它们列为"冻结前的数据基础"，所以
  留着。
- **三角色研究及其辅助部分**：`triad_main/`、`triad_data/`、`disc_main/`、
  `triad_analysis/`、`midband_roles/`、`midband_clar/`。论文里只占一小段，
  但它们是预注册过的研究，判定要能回溯。
- **被取代的那一版**：`v5_confirm/`（被 .pth 污染的原确认样本）、
  `v5_main_repair/`，事件记录在 `docs/v5_confirm_results.md` 文末；
  `forensics/` 是那次事件的隔离区，按原样保留。
- **产品支架的早期结果**：`products/` 和 `products_execution.log`
  （阻断任务上 0/180）。
- **标注材料和审计链**：`annotation/`、`annotation_llm_20261203/`、
  `annotation_human_202612/`，见下文"构念标注"。

这些目录的位置没有动，因为预注册文档、判定文件和分析脚本都按现在的路径
引用它们，挪了就对不上。

## 主线研究（按时间序）

| 目录 | 研究 | 状态 / 判定 | 结果文档 |
|---|---|---|---|
| `pilot/` | Study 0 无冲突基线 | 完成：八臂全零效应 | `archive/` 里 ICML_Proposal 文末附录、详细实验方案 §11.1 |
| `blocked_pilot/`, `blocked_main/{max,mid}/` | v4 blocked 主实验 | 完成：pooled NULL、倒 U、qwen-max 剂量 | `main_results_v4.md` |
| `confirm/` | v4 确认样本 | 完成：C1 复现/C2 不成立/C3 复现 | `confirm_results_v4.md` |
| `expand/`, `boost/` | 家族扩展 + 功效补足 | 完成：倒 U 4 族 6 配置 | `expand_results.md`, `boost_results.md` |
| `v5_main/`, `v5_confirm/`, `v5_confirm_r2/`, `v5_main_repair/` | v5 通知/内容分解 | 完成：M1 零、0/300 捷径违规；含 .pth 污染修复链 | `v5_results.md`, `v5_confirm_results.md` |
| `conflict_pilot/`, `conflict_mid8arm/`, `conflict_middiag/`, `mid_diag/`, `stakes_pilot/`, `local_calib*/` | 诊断/校准系列 | 完成（诊断级） | 各自 verdict/log |
| `ambiguity_data/` | 歧义主+确认（3+1.8k） | **C1 PASS 确认级**（OR=1.34） | `prereg_ambiguity*.md` |
| `probe/` | 3a 表征探针 | 完成：可解码/可分离/不可操纵 | `probe_results.md` |
| `products/` | 产品支架（blocked） | 完成：0/180、支架一阶 | `product_results.md` |
| `triad_data/`, `triad_main/`, `disc_main/`, `calib/` | ACL 2027 triad（21k+8.6k 判断） | 完成：H1/H2 不支持（天花板）；构念门 LLM 执行 | `triad_results.md` |
| `capability_e2/` | E2 能力梯度 | 完成：家族特异性 | `e2_capability_results.md` |
| `external_e3/` | E3 外部家族（Mistral） | 完成：基线地板 6.8% | `e3_external_results.md` |
| `midband_calib/`, `midband_main/`, `midband_roles/`, `midband_clar/` | E1 中带宽（6.8k） | 完成：P1 不复现（仅 kimi-mid） | `e1_midband_results.md` |
| `products_amb/` | E4 产品 × 歧义 | 完成：100% 天花板 + 0 违规 | `e4_product_amb_results.md` |
| `external_e5/` | E5 外部家族合规分解（6 个非中国开源权重候选的 M0 试点 + Gemma 4 31B / Devstral Small 2 主实验 2×1,440） | 完成：入选 2 个；**P1 未通过、P2 PASS**（通知惰性复制，内容效应未出现） | `e5_external_results.md`（`pod_e5_evidence/` 为 pod 侧日志与部署卡原件，不入 git） |

## 汇总与判定

- `verdicts/` — 全部机器可读判定（triad/E1-E5/歧义/校准）
- `manifests/` — 全部冻结 manifest（种子与 content_sha256）
- `triad_analysis/` — triad 双版本分析 JSON（LLM 门版 + 无门版）
- `admission_generation.json`, `products_execution.log` — 过程记录

## 构念标注（含审计链）

- `annotation/` — **triad 冻结预注册的原始标注目录**（commit 6225a73
  随预注册提交；responses/ 仅 template.csv——历次提交到该目录的数据
  已按取证规则隔离至下方拒收集）
- `annotation_llm_20261203/` — LLM 门正本（glm/deepseek/gpt，κ=0.514；
  含 packets/key/responses/report——**主门，偏差条目 4/7**）
- `annotation_human_202612/` — 人工门（材料就绪、未完成）；含
  四批拒收隔离与 `INTEGRITY_REJECT{,_2,_3}.md` 完整审计链；
  分发包与指南在此目录
- 拒收集：`rejected_20261204/`（#1 原始三份 + #2 两份"review"修饰版）、
  `_v3/`（#3）、`_v4/`（#4，v3 去 `_ai` 后缀拷贝）

## 证据与安全

- `forensics/pth_quarantine_20261119/` — v5 .pth 注入事件原件（取证
  README 在内）——**保留**
- `raw_runs/`（各研究内）— trusted_logs 哈希链 + ws 快照 = 证据原件。
  删除 `ws/` 可省 ~350MB 但会失去工作区原件——**未经明确确认不动**。

## 已清理（2026-12-04）

`ls_debug/`、`template_debug/`、`executor_smoke/`、`smoke/`（调试产物），
`__pycache__`×17、`.DS_Store`×8、`.pytest_cache`、`.Rhistory`，
重复目录 `annotation/`（与正本逐字节相同）。

## 已清理（2026-12-05）

动手之前先做了整仓备份（`~/Desktop/MIB_backup_2026-12-05.tar.gz`，不含
虚拟环境和凭据）。这次只删了两类东西：代码目录里的缓存（`__pycache__`、
`.pytest_cache`），以及 17 份散在各研究目录里、与 `manifests/` 中已入库副本
逐字节相同的 manifest。研究数据、运行原件、标注和审计链都没有动。
根目录的三份 11 月方案文档和第一版论文骨架移到了根目录的 `archive/`。
