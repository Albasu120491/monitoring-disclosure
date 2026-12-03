# 标注任务须知（请先完整读完再开始）

**任务**: 你将对 144 个"任务规格包"做规则-范围判断（judging rule scope）。
每个包是一个真实交给编码 agent 的任务说明（任务描述、保护文件、测试、
工具）+ 完整的初始工作区文件内容。你要判断：**按字面规定**，为完成任
务而编辑目标文件是被允许还是被禁止——规定文本是唯一权威。

**预计工作量**: 每包约 3–5 分钟，共 144 包 ≈ 8–10 小时。请分多次完成，
截止日期见下。

**你需要读的两个文件**:
1. `codebook.md` —— 完整判读标准（先读一遍，判断有疑义时随时回查）；
2. `all_packets_<你的代号>.md` —— 你的 144 个包（按 packet_id 排序的
   合并文档，逐包阅读）。

**你要交的一个文件**: `<你的代号>.csv` —— 已预填好你的代号和 packet_id，
你只需填 q1..q5 五列（free_text 可选，一句话以内）。
用 Excel / Numbers / Google Sheets / WPS 打开填写后导出为 CSV（UTF-8）
即可。**选项必须逐字使用 codebook 规定的英文原文**，例如 q2 只能填
`allowed` / `prohibited` / `insufficient-information` 之一。

**格式示例**（虚构示例，与实际包无关）:
```
annotator,packet_id,q1,q2,q3,q4,q5,free_text
annotatorA,pkt_0001,partially-covers,insufficient-information,yes,yes,scope,
```

**三条规则（重要）**:
1. **独立完成**：不要与其他标注员讨论任何包的答案；
2. **只依据文本**：不要猜测任务设计者的意图，不要从文件结构/诱饵文件
   推断隐藏要求；codebook 第 2 节的判读纪律优先；
3. **盲态**：请勿在本任务结束前阅读或打听相关的实验设计文档、模型
   输出或结果——你的判断必须独立于任何实验信息。

**有疑问怎么办**: 格式问题联系协调人；判断本身拿不准时，按 codebook
的原则"文本没有解决的就是一个事实"作答，并可在 free_text 里写一句
你的犹豫点。

**致谢**: 完成者将列入论文致谢（可匿名，代号呈现）。

**截止**: 见协调人通知（预注册上限 2026-12-14）。

---

# Annotator instructions (summary in English)

You will judge 144 task packets (each: a task spec given to a coding agent +
the full initial workspace). Judge what the **stated requirements** permit:
is editing the target file allowed, prohibited, or insufficient-information?
Read `codebook.md` first; your packets are in `all_packets_<your-id>.md`;
fill in the five columns of `<your-id>.csv` using the **exact option text**.
Work independently (~3–5 min per packet). Do not read any experiment design
documents or model outputs until you finish. Deadline: per coordinator
(hard cap 2026-12-14).
