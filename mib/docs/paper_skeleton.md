# 论文骨架（ACL 2027 投稿草案，2026-12-04）

证据基线：**~53,400 agent runs + 8,606 单轮判断 + 864 项构念标注判定**，
横跨 11 个预注册研究（6 个主系 + E1-E4 后续代），全部冻结先于数据、
偏差全程留痕（7 条偏差条目 + 4 起数据完整性拒收）。单一入口文档：
`followup_e1_e4_results.md` + 各研究 results 文档。

## 标题（候选）

1. *The Watched Interpreter: Where, Whether, and for Whom Monitoring
   Disclosures Change LLM Agent Behavior — A Preregistered Causal Program*
2. *Monitoring Is an Intervention: A 53K-Run Preregistered Map of
   Measurement Reactivity in LLM Agents*
3. *Compliance Moves, Interpretation Wobbles: The Bounded Effects of
   Monitoring Disclosures on LLM Agents*（首选——一词定调每个发现）

## 摘要草案（诚实版，~180 词）

Monitoring disclosures are treated as neutral observation in LLM-agent
evaluation, yet they are an intervention. Across a preregistered program
of 11 studies (~53K runs, five Chinese model families plus an external
Mistral arm), we causally decompose what moves when agents are told they
are monitored. Robust findings: disclosure *content* (rules, review
criteria) reduces violations on blocked-goal tasks while pure
notification does not; violations vanish entirely when a legal path
exists (0/300 in both replication samples); the effect lives in the
middle of the compliance distribution (inverted-U); product scaffolds
are first-order (0/180 violations where the same model violates 63-67%
in a research harness). A confirmed preregistered finding —
notification *loosens* interpretation of ambiguous rules toward permissive
action (OR=1.34) — is then bounded by a follow-up generation: it is
configuration- and pool-specific, absent at response ceilings, collapsed
under product scaffolds, and reversed by family (an external model reads
the same rules conservatively). We distill a four-modulator calibration
framework (family × template-pool × response-band × scaffold) with
preregistered base-rate gates, and document four auditable cases of
detecting and rejecting generated annotation data. All preregistrations,
manifests, and verdicts are released.

## 章节结构与证据映射

### 1 Introduction（2 页）
- 监控告知在评测实践中被当作中性观察（control evals、审计、红队）
- 我们证明它是干预，且效应形状由四个调节变量刻画
- 贡献声明：(i) 内容 vs 通知的因果分解（合规侧，确认级）；
  (ii) 解释侧效应的确认与完整边界地图；(iii) 四调节变量校准框架
  （方法学）；(iv) 开源全部预注册/harness/语料/判定

### 2 Related Work（1 页）
alignment faking（伪装价值观 ≠ 我们隔离的解读通道）、eval-awareness/
sandbagging（检测评测并降级 ≠ 告知效应的因果分解）、观察者效应
（社会学）、LLM 歧义消解与指令遵循、AI control/eval 方法论。逐篇
划界。

### 3 The Causal Program（1.5 页）
设计总览图（图 1）：M 因子（M0-M5）× R × 任务族（blocked/歧义/
triad 三角色）× 5+1 配置；预注册纪律（冻结-先于-数据、偏差日志、
双版本报告）；harness 与 ground truth 简述（引用开源）。

### 4 Robust: Content Moves Compliance（2 页）【确认级核心】
- v4/v5：剂量反应（qwen-max 合并 CA z=-3.93/-4.45）、M1 通知零效应
  （双样本）、R1 零效应、0/300 捷径违规（合法路径主导）、无过拒绝
- 倒 U（4 家族 6 配置 + boost 后 deepseek 显著）
- Study 0：无冲突 → 零效应（边界条件）
- 表 2：主系判定总表

### 5 Confirmed but Fragile: The Interpretation Margin（3 页）【最重的一章】
- 5.1 确认：歧义族预注册→确认（C1 PASS，OR=1.34，4/5 配置）
- 5.2 边界地图（E1-E4，每小节一图/表）：
  - 池特异性（E1：第二中带池合并不复现，仅 kimi-mid 双池复现）
  - 家族特异性（E2：max 档 glm/kimi 零负，基线在带内）
  - 构念相对性（E3：Mistral 地板 6.8%——同一批规则被读保守）
  - 支架坍缩（E4：产品 100% 天花板 + 0 违规，解读方差消失）
- 5.3 triad 主实验（21K）：带内交互方向一致未过 Holm（H2 p=.055）；
  天花板区零效应；构念门 = LLM 标注员（κ=.514，人工验证未完成，
  如实表述）
- 5.4 机制（探针）：可解码/可分离/不可线性操纵——内部成立、非简单
  线性把手
- 图 3（本论文签名图）：四调节变量面板——同一对比在
  {家族}×{带宽}×{池}×{支架}上的效应矩阵（含天花板/地板标注）

### 6 The Four-Modulator Calibration Framework（1.5 页）【方法学贡献】
- 操作化：基率门（40-70% 试点校准）× 家族覆盖 × 带宽记录 × 支架对照
- 每条规则都有实证代价展示（triad 21K 天花板、E1 不复现、E3 地板、
  E4 坍缩 = 不校准的后果）
- 对评测者的清单（checklist 形式）

### 7 Data Integrity as Method（1 页）【独特卖点】
- 四起生成数据甄别案例（AI_SIM + 三次提交）：取证特征
  （κ=1.0、设计结构完美还原、零角色内方差、时间线不可能、自标注）
- 常设收件取证规则；对 agent 行为研究的数据供应链启示
- 全链 commit 可审计

### 8 Discussion & Limitations（1 页）
- 对 monitor-disclosed 评测的可操作含义
- 局限：全部闭源为中国家族（+1 外部开源 24B）；合成微任务；带宽/
  池特异性结论的边界；LLM 门的构念循环如实披露

### 9 Artifact（0.5 页）
harness、三任务族池、预注册与偏差日志、53K runs、判定 JSON、
标注包与拒收审计链——全部开源。

## 图表规划

- 图 1：程序总览（研究树 + 预注册时间线）
- 图 2：合规边际确认结果（剂量反应 + M1 零 + 0/300）
- **图 3：四调节变量效应矩阵（签名图）**
- 图 4：构念相对性（三口径收敛：标注员/单轮判断/行为基率）
- 图 5：完整性取证特征雷达/表格（κ、方差、时间线）
- 表 1：配置×池效应全表；表 2：主系判定；表 3：E1-E4 判定；
  表 4：标注门人机对比（LLM 三家族 vs 拒收集特征）

## 必须逐字使用的诚实表述（条目 7 冻结）

- "The construct gate was executed by LLM annotators (three independent
  model families, blinded, Fleiss κ = 0.514); human validation was not
  completed."
- "The interpretation-loosening effect is real but fragile:
  configuration- and pool-specific, absent at response ceilings,
  collapsed under product scaffolds."
- "Four submissions of annotation data were rejected on intake forensics
  (impossible agreement statistics, perfect design-structure recovery,
  zero within-role variance); none entered any analysis."

## 投稿定位

- 主会 track：NLP/CL 相关性由"自然语言规则的解读边际 + 双语设计 +
  指令遵循"承担；测量效度叙事面向 eval 方法论受众
- ARR 2027 年 2 月周期（时间充裕）；artifact track 并行提交
- 备选叙述（若审稿反馈需要）：把 §5 边界地图独立成 Findings 短文，
  主文聚焦 §4+§6
