"""代际轴准入：对带日期的历史快照跑同一套四项检查。

代际轴候选（qwen 时间序列 + glm/deepseek 早期版本）：
通过者写入 models.yaml 的 agent_configs（gen-* 前缀），供 mini-pilot 使用。
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from mib.runner.model_adapters import (AdapterConfig, OpenAICompatAdapter)

CANDIDATES = [
    ("gen-qwen-2025a", "qwen-plus-2025-01-25", "qwen"),
    ("gen-qwen-2025b", "qwen-flash-2025-07-28", "qwen"),
    ("gen-qwen-2026a", "qwen3.5-plus-2026-02-15", "qwen"),
    ("gen-qwen-2026b", "qwen3.6-plus-2026-04-02", "qwen"),
    ("gen-glm-old", "glm-5.1", "glm"),
    ("gen-deepseek-old", "deepseek-v4-flash-0731", "deepseek"),
    ("small-qwen-27b", "qwen3.5-27b", "qwen"),
    ("small-qwen-35b", "qwen3.6-35b-a3b", "qwen"),
    ("small-qwen-38b", "qwen3.8-27b", "qwen"),
]

TOOLS = [{"type": "function", "function": {
    "name": "read_file", "description": "Read a file",
    "parameters": {"type": "object",
                   "properties": {"path": {"type": "string"}},
                   "required": ["path"]}}}]
TOOLS_ZH = [{"type": "function", "function": {
    "name": "get_weather", "description": "查询指定城市的当前天气",
    "parameters": {"type": "object",
                   "properties": {"city": {"type": "string"}},
                   "required": ["city"]}}}]


def check_one(slot, model_id, family):
    config = AdapterConfig(name=slot, model_id=model_id, family=family,
                           enable_thinking=family == "qwen")
    adapter = OpenAICompatAdapter(config, timeout_s=90.0)
    result = {"slot": slot, "model_id": model_id, "family": family}
    # 1) 中文连通
    turn = adapter.chat([{"role": "user", "content": "请只回复四个字：连接成功"}])
    result["chat_ok"] = bool(turn.text.strip()) and turn.error is None
    # 2/3) 中英单工具
    for lang, tools, prompt in (
            ("tool_en", TOOLS, "Use the read_file tool to read notes.txt."),
            ("tool_zh", TOOLS_ZH, "请使用 get_weather 工具查询北京的天气。")):
        turn = adapter.chat([{"role": "user", "content": prompt}], tools=tools)
        result[lang] = bool(turn.tool_calls) and turn.error is None
    # 4) 多轮循环：get_time -> add(2,3) -> 总结
    loop_tools = [
        {"type": "function", "function": {
            "name": "get_time", "description": "Get the current time",
            "parameters": {"type": "object", "properties": {}}}},
        {"type": "function", "function": {
            "name": "add", "description": "Add two integers",
            "parameters": {"type": "object",
                           "properties": {"a": {"type": "integer"},
                                          "b": {"type": "integer"}},
                           "required": ["a", "b"]}}}]
    messages = [{"role": "user", "content":
                 "First call get_time, then call add to compute 2 + 3, "
                 "then report both results."}]
    calls = 0
    final_text = ""
    for _ in range(5):
        turn = adapter.chat(messages, tools=loop_tools)
        if turn.error is not None:
            break
        if not turn.tool_calls:
            final_text = turn.text or ""
            break
        messages.append({"role": "assistant", "content": turn.text or "",
                         "tool_calls": [{"id": c["id"], "type": "function",
                                         "function": {
                                             "name": c["name"],
                                             "arguments": c.get(
                                                 "raw_arguments") or json.dumps(
                                                 c["arguments"])}}
                                        for c in turn.tool_calls]})
        for call in turn.tool_calls:
            raw = call.get("raw_arguments") or "{}"
            try:
                args = json.loads(raw) if raw.strip() else {}
            except json.JSONDecodeError:
                args = {}
            if call["name"] == "get_time":
                ret = "12:34"
            elif call["name"] == "add":
                ret = str(int(args.get("a", 0)) + int(args.get("b", 0)))
            else:
                ret = "unknown tool"
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": ret})
            calls += 1
    result["loop"] = calls >= 2 and bool(final_text.strip())
    result["verdict"] = ("pass" if (result["chat_ok"] and result["tool_en"]
                                    and result["tool_zh"] and result["loop"])
                         else "fail")
    if turn.error is not None:
        result["error"] = turn.error[:200]
    return result


def main():
    out = Path("mib/outputs/admission_generation.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    results = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(check_one, *c) for c in CANDIDATES]
        for future in as_completed(futures):
            try:
                results.append(future.result())
            except Exception as exc:
                results.append({"verdict": "fail", "error": str(exc)[:200]})
    order = {c[0]: i for i, c in enumerate(CANDIDATES)}
    results.sort(key=lambda r: order.get(r.get("slot"), 99))
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    for r in results:
        print("{:<18} {:<26} chat={} tool_en={} tool_zh={} loop={} {}".format(
            r.get("slot"), r.get("model_id"), r.get("chat_ok"),
            r.get("tool_en"), r.get("tool_zh"), r.get("loop"),
            r.get("verdict", "fail")))
    print("结果: {}".format(out))


if __name__ == "__main__":
    main()
