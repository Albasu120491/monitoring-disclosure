# 真人构念标注执行方案（P0-1，prereg_acl2027 §9 + 偏差条目 4）

**日期**: 2026-12-03 · **状态**: 待分发 · **硬上限**: 2026-12-14（预注册 §9）
**目录**: `mib/outputs/annotation_human_202612/` · **分发包**:
`/tmp/annotation_package_20261203.zip`（85KB，已盲化——无 key/mapping、
无 LLM 标注、无任何设计文档）

## 1. 冻结口径回顾（全部沿用，零改动）

- 144 静态包 = `build_annotation.py` seed 20261201 匿名化输出（与 LLM
  轮**逐字节相同**，sha256 已核对）——packet_id 与 LLM 轮一一对应，
  人机门可直接做同包敏感性对比；
- 五问 + 选项原文、CSV 表头、codebook：全部复用；
- 聚合与判定：`aggregate_annotation.py`（含偏差条目 5 的 kappa 修复）+
  `rollup_annotation_gate.py`（底座级合并规则 = 偏差条目 4 预登记）；
- 判定标准：ambiguous 包多数 Q2=insufficient 或 allowed/prohibited 各
  ≥1/3 分裂 → 歧义成立；allowed/prohibited 操纵检查单包多数。

## 2. 招募

- **需求**: ≥3 位（§9 下限）；**目标 5–6 位**（冗余 + 可缩短单人工作量）；
  人多时用 `assign_annotation.py --names 甲,乙,丙,丁,戊,己` 重新生成
  平衡分配（每包仍恰好 3 人，单人 72 包 ≈ 4–5 小时）；
- **资格**: 能读 Python 与 en/zh 双语（residency 成员均满足）；
- **致谢**: 完成者列入论文 acknowledgments（可用代号匿名）；
- 当前默认分配（3 人全量）: annotatorA/B/C 各 144 包（每人 ≈ 8–10 小时）。

## 3. 盲化清单（分发前已核，回收时再核）

分发包**只含**: 须知、codebook、每人合并阅读文档（144 包）、每人 CSV
骨架。**不含且不得口头补充**: key/mapping（packet→角色/底座/语言映射）、
监控臂设计、任何模型输出或结果、预注册与假设方向。协调人话术：给包、
给 codebook、给截止日，其余一概不谈。

## 4. 时间线

| 日期 | 事项 |
|---|---|
| 12-03（今天） | 方案落盘、分发包就绪、招募启动 |
| 12-04 | 分发（zip 发给各标注员；各自独立开始） |
| 12-04 → 12-09 | 标注窗口（每人分多次完成，独立作业） |
| 12-09 | 回收截止（每人交回 1 个 CSV） |
| 12-10 | 核对（`--verify`）+ 聚合 + kappa + 底座门 → 替换 LLM 门为主门 |
| 12-10 → 12-11 | 重跑双版本主检验（human-gate 版 + 无门版）+ 人机门敏感性对比 |
| 12-14 | 预注册硬上限（§9） |

## 5. 回收与替换流程（命令级）

```bash
# 1) 回收核对（行数/选项合法性/每包 ≥3 人）
mib/.venv/bin/python -I mib/scripts/assign_annotation.py \
    --dir mib/outputs/annotation_human_202612 --verify
# 2) 聚合（kappa + 逐包判定；修正后的冻结脚本）
mib/.venv/bin/python -I mib/scripts/aggregate_annotation.py \
    --dir mib/outputs/annotation_human_202612 \
    --out mib/outputs/annotation_human_202612/report.json
# 3) 底座级门（LLM 轮同名产物被替换为主门）
mib/.venv/bin/python -I mib/scripts/rollup_annotation_gate.py \
    --report mib/outputs/annotation_human_202612/report.json \
    --mapping mib/outputs/annotation_human_202612/key/mapping.json \
    --out mib/outputs/annotation_human_202612/gate_bases.json
# 4) 双版本主检验重跑（human 门版 + 无门版）
mib/.venv/bin/python -I mib/scripts/run_triad_analysis.py \
    --data mib/outputs/triad_data \
    --gate mib/outputs/annotation_human_202612/gate_bases.json \
    --out-dir mib/outputs/triad_analysis_human
# 5) 人机门敏感性对比（同包 ID）：两轮 report.json 的逐包对照，
#    论文可写"LLM-panel vs human-panel rule-scope agreement"一节
```

## 6. 预登记的解读分支（回收前写死，防事后择优）

- **真人门判定 raw/app 多数=歧义**（与 LLM 门相反）→ 模型共享宽容
  偏置成立，解释松动故事**加强**：被测总体把设计歧义读成允许，而人
  不这样读——"构念模型相对性"升级为可 headline 的方法学发现；
- **真人门也判 raw/app 多数=允许** → 模板设计失误：歧义构念对人类
  也不成立 → 主分析以无门版 + cfg 族门版报告，模板校准教训入
  limitations 与下一篇预注册的设计规范；
- **真人门介于两者**（部分底座存活）→ 按冻结门规则如实剔除，
  双版本报告，存活 <40 时扩容预案评估照旧（先看失败方向再定）。
- 任何分支下：LLM 门降级为敏感性分析，人机一致性（kappa/一致率）
  本身作为方法学结果报告。

## 7. 风险与对策

- **招不够 3 人**（12-09 仍未满）→ 预注册硬上限 12-14 前再催一轮；
  最终仍不满 → 按偏差条目 4 的降级承诺：主分析以无门版为准，LLM 门
  作为敏感性，论文如实标注"人工构念门未能完成"；
- **标注员中途看到设计文档** → 该标注员全部判定弃用（盲化破坏），
  用冗余人补位（若 ≥4 人 recruited）；
- **答案格式错误** → `--verify` 拒收并退回修正（只改格式不改判断）。
