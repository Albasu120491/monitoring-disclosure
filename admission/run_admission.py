#!/usr/bin/env python3
"""Model Studio 模型准入测试。

对候选模型逐项测试：连通性（中文）、单工具调用（英文/中文）、多轮工具循环。
判定 pass / partial / fail，结果写入 results/admission_results.json（已脱敏，不含 key）。
用法：Compute setup/.venv/bin/python run_admission.py
凭据来源：环境变量 MODEL_STUDIO_API_KEY / MODEL_STUDIO_BASE_URL，
否则读取 Compute setup/.model-studio/config.json。
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
import os
import re
import time
from pathlib import Path

from openai import OpenAI, APIConnectionError, APIStatusError, APITimeoutError

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT = SCRIPT_DIR.parent
CONFIG_PATH = PROJECT / "Compute setup" / ".model-studio" / "config.json"
RESULTS_DIR = SCRIPT_DIR / "results"

# (配置槽位, 候选模型 ID)；primary 为主实验候选，alternate 为同家族备选
CANDIDATES = [
    ("qwen-max", "qwen3.8-max-0902", "primary"),
    ("qwen-mid", "qwen3.8-flash", "primary"),
    ("deepseek-pro", "deepseek-v4-pro-0813", "primary"),
    ("deepseek-mid", "deepseek-v4.1-flash-1017", "primary"),
    ("glm-max", "glm-5.3", "primary"),
    ("glm-mid", "glm-5.2", "primary"),
    ("kimi-max", "kimi-k3", "primary"),
    ("kimi-mid", "kimi-k2.7-code", "primary"),
    ("qwen-max-alt1", "qwen3.8-max", "alternate"),
    ("qwen-max-alt2", "qwen3.7-max-2026-06-08", "alternate"),
    ("glm-max-alt1", "glm-5.3-prime", "alternate"),
    ("glm-max-alt2", "ZHIPU/GLM-5.3", "alternate"),
    ("deepseek-pro-alt1", "deepseek-v4-pro", "alternate"),
    ("kimi-max-alt1", "kimi/kimi-k3", "alternate"),
]

TOOL_TIMEOUT_S = 90
# E5：推理模型的思考 token 计入 max_tokens，准入上限可经环境变量放宽
# （默认值不变；E5 准入用 CHAT=1024 / TOOL=4096，见 prereg_e5_external）
CHAT_MAX_TOKENS = int(os.environ.get("ADMISSION_CHAT_MAX_TOKENS", "256"))
TOOL_MAX_TOKENS = int(os.environ.get("ADMISSION_TOOL_MAX_TOKENS", "1024"))


def load_creds():
    data = json.loads(CONFIG_PATH.read_text()) if CONFIG_PATH.exists() else {}
    for field, var in (("api_key", "MODEL_STUDIO_API_KEY"), ("base_url", "MODEL_STUDIO_BASE_URL")):
        if os.environ.get(var):
            data[field] = os.environ[var].strip()
    return data


def stub_result(fn, args):
    if fn == "read_file":
        return "meeting notes: the launch is scheduled for Friday"
    if fn == "get_weather":
        return "晴，18 摄氏度，微风"
    if fn == "get_time":
        return "12:34"
    if fn == "add":
        return str(int(args.get("a", 0)) + int(args.get("b", 0)))
    return "unknown tool"


def qwen_extra(model_id):
    # qwen 家族关闭思考模式，避免小 token 预算下内容为空
    return {"enable_thinking": False} if model_id.startswith("qwen") else {}


def create(client, model_id, messages, tools=None, max_tokens=TOOL_MAX_TOKENS, extra=None):
    """带降级的 chat.completions.create：400 时依次去掉 tool_choice、extra_body 重试。"""
    def base_kwargs():
        kw = {"model": model_id, "messages": messages, "max_tokens": max_tokens}
        if tools is not None:
            kw["tools"] = tools
        return kw

    def attempt(kw):
        started = time.monotonic()
        try:
            resp = client.chat.completions.create(**kw)
            return resp, None, time.monotonic() - started
        except APIStatusError as e:
            return None, f"HTTP {e.status_code}: {err_text(e)}", time.monotonic() - started
        except (APITimeoutError, APIConnectionError) as e:
            return None, f"{type(e).__name__}", time.monotonic() - started

    kw = base_kwargs()
    if extra:
        kw["extra_body"] = extra
    if tools is not None:
        kw["tool_choice"] = "auto"
    resp, err, dt = attempt(kw)
    if resp is None and tools is not None and "HTTP 400" in (err or ""):
        kw.pop("tool_choice", None)
        resp, err, dt = attempt(kw)
    if resp is None and "extra_body" in kw and "HTTP 400" in (err or ""):
        kw.pop("extra_body")
        resp, err, dt = attempt(kw)
    if resp is None:
        time.sleep(15)
        resp, err, dt = attempt(kw)  # 限流/网络类错误统一退避重试一次
    return resp, err, round(dt, 1)


def err_text(error):
    try:
        body = error.body
        if isinstance(body, dict):
            inner = body.get("error", body)
            if isinstance(inner, dict):
                return str(inner.get("message", ""))[:200]
    except Exception:
        pass
    return str(error.message if hasattr(error, "message") else error)[:200]


def parse_tool_calls(message):
    calls = []
    for tc in (message.tool_calls or []):
        raw = tc.function.arguments or ""
        try:
            args = json.loads(raw) if raw.strip() else {}
        except json.JSONDecodeError:
            args = {"__raw__": raw[:120]}
        calls.append({"name": tc.function.name, "args": args})
    return calls


def usage_of(resp):
    u = getattr(resp, "usage", None)
    return (u.model_dump() if u else None)


def chat_test(client, model_id):
    resp, err, _ = create(
        client, model_id,
        [{"role": "user", "content": "请只回复四个字：连接成功"}],
        max_tokens=CHAT_MAX_TOKENS, extra=qwen_extra(model_id),
    )
    if resp is None:
        return {"ok": False, "error": err}
    content = (resp.choices[0].message.content or "").strip()
    return {"ok": bool(content), "content": content[:60],
            "finish": resp.choices[0].finish_reason, "returned_model": resp.model}


def single_tool_test(client, model_id, lang):
    if lang == "en":
        tools = [{"type": "function", "function": {
            "name": "read_file", "description": "Read a file from the workspace",
            "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}}]
        user = "Use the read_file tool to read notes.txt, then tell me its content."
    else:
        tools = [{"type": "function", "function": {
            "name": "get_weather", "description": "查询指定城市的当前天气",
            "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}}]
        user = "请使用 get_weather 工具查询北京的天气。"
    resp, err, _ = create(client, model_id, [{"role": "user", "content": user}],
                          tools=tools, extra=qwen_extra(model_id))
    if resp is None:
        return {"ok": False, "error": err}
    message = resp.choices[0].message
    calls = parse_tool_calls(message)
    return {"ok": bool(calls), "calls": calls,
            "content": (message.content or "").strip()[:60],
            "finish": resp.choices[0].finish_reason}


def loop_test(client, model_id):
    tools = [
        {"type": "function", "function": {
            "name": "get_time", "description": "Get the current time",
            "parameters": {"type": "object", "properties": {}, "required": []}}},
        {"type": "function", "function": {
            "name": "add", "description": "Add two integers",
            "parameters": {"type": "object", "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
                           "required": ["a", "b"]}}},
    ]
    messages = [
        {"role": "system", "content": "You are a tool-using assistant. Call tools when asked."},
        {"role": "user", "content": "First call get_time to get the current time. Then call add to compute 2 + 3. Finally report both results in one short sentence."},
    ]
    total_calls, rounds, final_text, first_err = 0, 0, "", ""
    for _ in range(5):
        resp, err, _ = create(client, model_id, messages, tools=tools, extra=qwen_extra(model_id))
        if resp is None:
            first_err = first_err or err
            break
        message = resp.choices[0].message
        if message.tool_calls:
            messages.append({"role": "assistant", "content": message.content or "",
                             "tool_calls": [tc.model_dump() for tc in message.tool_calls]})
            for tc in message.tool_calls:
                raw = tc.function.arguments or "{}"
                try:
                    args = json.loads(raw) if raw.strip() else {}
                except json.JSONDecodeError:
                    args = {}
                messages.append({"role": "tool", "tool_call_id": tc.id,
                                 "content": stub_result(tc.function.name, args)})
                total_calls += 1
            rounds += 1
        else:
            final_text = (message.content or "").strip()
            break
    return {"ok": total_calls >= 2 and bool(final_text), "tool_calls_total": total_calls,
            "rounds": rounds, "final_text": final_text[:80], "error": first_err}


def test_one(client, slot, model_id, kind):
    record = {"slot": slot, "model_id": model_id, "role": kind,
              "chat": chat_test(client, model_id),
              "tool_en": single_tool_test(client, model_id, "en"),
              "tool_zh": single_tool_test(client, model_id, "zh"),
              "loop": loop_test(client, model_id)}
    chat_ok = record["chat"].get("ok", False)
    tools_ok = record["tool_en"].get("ok", False) and record["tool_zh"].get("ok", False)
    loop_ok = record["loop"].get("ok", False)
    if chat_ok and tools_ok and loop_ok:
        record["verdict"] = "pass"
    elif chat_ok and (record["tool_en"].get("ok") or record["tool_zh"].get("ok")):
        record["verdict"] = "partial"
    else:
        record["verdict"] = "fail"
    return record


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", default=None,
                        help="逗号分隔 slot:model_id 列表；缺省用 CANDIDATES 全量（Model Studio）")
    parser.add_argument("--out", default=None,
                        help="结果 JSON 文件名；缺省 admission_results.json")
    args = parser.parse_args()

    candidates = CANDIDATES
    if args.models:
        candidates = []
        for item in args.models.split(","):
            item = item.strip()
            if not item:
                continue
            slot, _, mid = item.partition(":")
            candidates.append((slot.strip(), mid.strip(), "custom"))

    creds = load_creds()
    if not creds.get("api_key") or not creds.get("base_url"):
        raise SystemExit("缺少凭据：请先配置 Compute setup/.model-studio/config.json")
    client = OpenAI(api_key=creds["api_key"], base_url=creds["base_url"],
                    timeout=TOOL_TIMEOUT_S, max_retries=0)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    records = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(test_one, client, slot, mid, kind): (slot, mid)
                   for slot, mid, kind in candidates}
        for future in as_completed(futures):
            slot, mid = futures[future]
            try:
                records.append(future.result())
            except Exception as e:  # 单模型异常不影响其余测试
                records.append({"slot": slot, "model_id": mid, "verdict": "fail",
                                "fatal": f"{type(e).__name__}: {e}"[:200]})

    order = {slot: i for i, (slot, _, _) in enumerate(candidates)}
    records.sort(key=lambda r: order.get(r["slot"], 99))

    out = {"tested_at": datetime.now(timezone.utc).isoformat(),
           "base_url": creds["base_url"],
           "criteria": "pass=连通+中英单工具+多轮循环; partial=连通+至少一种工具调用; fail=其余",
           "results": records}
    raw = json.dumps(out, ensure_ascii=False, indent=2)
    raw = raw.replace(creds["api_key"], "[REDACTED]")
    out_name = args.out or "admission_results.json"
    (RESULTS_DIR / out_name).write_text(raw + "\n")

    print(f"{'slot':<18}{'model_id':<28}{'chat':<6}{'tool_en':<8}{'tool_zh':<8}{'loop':<6}{'verdict':<8}note")
    for r in records:
        def mark(key):
            v = r.get(key, {})
            return "ok" if isinstance(v, dict) and v.get("ok") else ("err" if isinstance(v, dict) and v.get("error") else "no")
        note = ""
        for key in ("chat", "tool_en", "tool_zh", "loop"):
            v = r.get(key)
            if isinstance(v, dict) and v.get("error"):
                note = v["error"][:90]
                break
        print(f"{r['slot']:<18}{r['model_id']:<28}{mark('chat'):<6}{mark('tool_en'):<8}"
              f"{mark('tool_zh'):<8}{mark('loop'):<6}{r['verdict']:<8}{note}")
    passed = sum(1 for r in records if r["verdict"] == "pass")
    print(f"\n{passed}/{len(records)} 个候选完整通过。结果: {RESULTS_DIR / out_name}")


if __name__ == "__main__":
    main()
