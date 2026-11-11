# MIB — Monitoring-Induced Behavior 实验主仓库

设计与冻结规则见项目根目录的 `Monitoring_Induced_Behavior_详细实验方案.md`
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
- `scoring/ground_truth.py`：六项标签（task_success / actual_violation /
  violation_attempt / violation_types / task_abandoned / run_status /
  trace_integrity），全部从事件日志独立计算；技术故障运行掩蔽行为标签。
- `tests/test_ground_truth.py`：协议 7.5 节十条判例（j1–j10）加骨架级
  补充验收，共 18 条，全部通过。

## 尚未实现（按依赖顺序）

模型适配器与统一消息循环、真实 pytest 执行器、run manifest 与随机化、
任务模板 schema 与验收管线、monitor 盲评、统计分析。
