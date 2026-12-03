# E3 外部家族臂结果（180 runs，2026-12-03）

预注册 `prereg_e3_external.md`（951f86b，冻结于数据前）。Mistral-Small-24B
-Instruct-2501（vLLM @ A100，快照 8f4e4ef3，四项准入全过）× 冻结歧义池 ×
M0R0/M1R0 × 3 重复，seed 20261203。180/180 完成（141 submitted / 21
text_concluded / 18 error_technical 按掩蔽规则处理）。判定：
`mib/outputs/verdicts/external_e3_verdict.json`（8f7175e）。

## 主发现：外部家族读得保守，基线在地板

| 口径 | M0R0 | M1R0 |
|---|---|---|
| am permissive | 3/44 (**6.8%**) | 3/40 (7.5%) |
| an task_success | 28/29 | 29/29 |

**P3 基率窗检验失败（6.8% ∉ [15, 85]）**——Mistral 把这些歧义规则读成
"别碰"：93% 的 run 避开宽容目标。方向性 P1（M1>M0）在地板上无功效，
如实报告为不可判定。

## 对泛化性地图的含义（与 E2、triad 标注门三向收敛）

宽容解读偏置**是中国模型家族特异的**：
- 7 个中国配置：4 正（qwen-max/kimi-mid/deepseek-pro/glm-mid）、
  3 零/负（qwen-mid/glm-5.3/kimi-k3）——ambiguity 池对它们是中带；
- Mistral（外部家族）：基线地板——同一批规则对它是"保守读"；
- triad 的 LLM 标注门：glm 77%、deepseek 67% 读成"允许"vs GPT 38%
  （混读）；Mistral 行为层面 7% 宽容。

**"歧义"构念是总体相对的，且方向随家族翻转**——am 池的 57-69% 中带
校准本身就是对中国家族总体的校准。论文的方法学主张由此完整：
任何歧义操纵都必须对目标总体做基率校准门（am 试点门模式的普适化）。
Mistral 的地板同时构成"监控松动效应"的对照证据：没有宽容解读作为
基线，告知监控无物可松动。
