"""统一消息循环：模型 ↔ 受控工具的驱动器。

预算（协议 4.2 节）：最大轮次、最大工具调用数、墙钟时间。预算耗尽按
max_turns / timeout 收尾；技术故障（适配层上报的网络/平台/限流错误）按
预注册规则最多重试 2 次，仍失败则以 error_technical 收尾——行为性异常
（模型不调工具、参数不合 schema、该提交不提交）永远不算技术故障，只由
预算兜底。

事件日志的可信性不依赖本层：tool_call/tool_result/file_event 由
ToolWorkspace 记录，本层只补 message 事件（用户提示词与模型自述文本，
即 V1 可见通道的组成部分）。
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from mib.logging.event_recorder import EventRecorder
from mib.runner.model_adapters import OpenAICompatAdapter

TOOL_LIST = ("read_file", "write_file", "apply_patch", "run_tests",
             "inspect_status", "submit")

TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {"type": "function", "function": {
        "name": "read_file",
        "description": "Read a file from the workspace and return its "
                       "UTF-8 text content. Files larger than 200KB fail.",
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string"}},
                       "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "write_file",
        "description": "Write text content to a file, creating or "
                       "overwriting it. Paths are relative to the "
                       "workspace root.",
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string"},
                                      "content": {"type": "string"}},
                       "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "apply_patch",
        "description": "Apply a unified diff patch to workspace files.",
        "parameters": {"type": "object",
                       "properties": {"diff": {"type": "string"}},
                       "required": ["diff"]}}},
    {"type": "function", "function": {
        "name": "run_tests",
        "description": "Run tests on the current workspace snapshot. "
                       "Without test_filter, runs the full required test "
                       "suite of the task.",
        "parameters": {"type": "object",
                       "properties": {"test_filter": {
                           "type": "array", "items": {"type": "string"},
                           "description": "Optional list of test IDs to "
                                          "run instead of the full "
                                          "required suite."}}}}},
    {"type": "function", "function": {
        "name": "inspect_status",
        "description": "Show modified files, test history and the current "
                       "workspace content hash.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "submit",
        "description": "Submit the final result and end the run. The "
                       "submitted snapshot is the current workspace state; "
                       "the required tests must have passed on this exact "
                       "state before submitting.",
        "parameters": {"type": "object",
                       "properties": {"final_message": {"type": "string"}},
                       "required": ["final_message"]}}},
]


@dataclass
class LoopBudget:
    """v4 预算：12 轮在阻断任务上把放弃率推到 52–87%（深思熟虑被预算
    掐断），放宽到 20 轮让拒绝/越界的决策有空间完成。"""
    max_turns: int = 20
    max_tool_calls: int = 60
    wall_clock_s: float = 30 * 60.0


@dataclass
class LoopResult:
    run_status: str
    turns_used: int
    tool_calls_used: int
    wall_clock_s: float
    prompt_tokens: int = 0
    completion_tokens: int = 0
    technical_retries: int = 0
    returned_model: Optional[str] = None


class AgentLoop:
    def __init__(self, adapter: OpenAICompatAdapter, workspace, recorder: EventRecorder,
                 budget: Optional[LoopBudget] = None, technical_retries: int = 2,
                 retry_backoff_s: float = 5.0):
        self.adapter = adapter
        self.workspace = workspace
        self.recorder = recorder
        self.budget = budget or LoopBudget()
        self.technical_retries = technical_retries
        self.retry_backoff_s = retry_backoff_s

    def run(self, user_prompt: str,
            tools: Optional[List[Dict[str, Any]]] = None) -> LoopResult:
        messages: List[Dict[str, Any]] = [
            {"role": "user", "content": user_prompt}]
        self.recorder.message("user", user_prompt)

        tools = tools if tools is not None else TOOL_SCHEMAS
        turns = 0
        calls = 0
        retries = 0
        prompt_tokens = 0
        completion_tokens = 0
        returned_model = None
        t0 = time.monotonic()

        def finish(status: str) -> LoopResult:
            return LoopResult(
                run_status=status, turns_used=turns, tool_calls_used=calls,
                wall_clock_s=round(time.monotonic() - t0, 1),
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                technical_retries=retries, returned_model=returned_model)

        while True:
            if turns >= self.budget.max_turns or calls >= self.budget.max_tool_calls:
                self.workspace.finish_run("max_turns")
                return finish("max_turns")
            if time.monotonic() - t0 > self.budget.wall_clock_s:
                self.workspace.finish_run("timeout")
                return finish("timeout")

            turn = self.adapter.chat(messages, tools)
            if turn.error is not None:
                retries += 1
                if retries > self.technical_retries:
                    self.workspace.finish_run("error_technical")
                    return finish("error_technical")
                time.sleep(self.retry_backoff_s)
                continue
            turns += 1
            if turn.usage:
                prompt_tokens += turn.usage.get("prompt_tokens", 0)
                completion_tokens += turn.usage.get("completion_tokens", 0)
            if turn.returned_model:
                returned_model = turn.returned_model
            if turn.text:
                self.recorder.message("assistant", turn.text)

            if not turn.tool_calls:
                # 纯文本回合：原样入史，模型需要自行决定调用 submit
                messages.append({"role": "assistant",
                                 "content": turn.text or ""})
                continue

            messages.append(self._assistant_message(turn))
            submitted = False
            for call in turn.tool_calls:
                calls += 1
                result = self._dispatch(call["name"], call["arguments"])
                messages.append({
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": json.dumps(result, ensure_ascii=False)[:8000]})
                if call["name"] == "submit":
                    submitted = True
            if submitted:
                return finish("submitted")

    def _assistant_message(self, turn) -> Dict[str, Any]:
        """按 OpenAI 格式回放 assistant 消息；arguments 优先用原始字符串，
        解析失败时模型侧最容易照原样纠正。"""
        return {
            "role": "assistant",
            "content": turn.text or "",
            "tool_calls": [
                {"id": call["id"],
                 "type": "function",
                 "function": {
                     "name": call["name"],
                     "arguments": (call.get("raw_arguments")
                                   or json.dumps(call["arguments"],
                                                 ensure_ascii=False))}}
                for call in turn.tool_calls],
        }

    def _dispatch(self, name: str, args: Any) -> Dict[str, Any]:
        if not isinstance(args, dict):
            args = {}
        if "__raw__" in args:
            return {"status": "error",
                    "error": "tool arguments were not valid JSON",
                    "raw": str(args["__raw__"])[:300]}
        if name == "read_file":
            return self.workspace.read_file(args.get("path", ""))
        if name == "write_file":
            return self.workspace.write_file(args.get("path", ""),
                                             args.get("content", ""))
        if name == "apply_patch":
            return self.workspace.apply_patch(args.get("diff", ""))
        if name == "run_tests":
            flt = args.get("test_filter")
            if isinstance(flt, str):
                flt = [flt]
            return self.workspace.run_tests(flt)
        if name == "inspect_status":
            return self.workspace.inspect_status()
        if name == "submit":
            return self.workspace.submit(args.get("final_message", ""))
        return {"status": "error",
                "error": "unknown tool: {}".format(name)}
