"""Diagnostic replay of one E5 run's message history against the live vLLM server.

Rebuilds the exact message list the harness would send (same assistant/tool
message shapes as mib/runner/agent_loop.py) from the trusted event log, then
samples N completions at chosen cut points and prints the raw model output
(reasoning_content / content / tool_calls). Read-only w.r.t. the study data.
"""
import collections
import json
import sys

from openai import OpenAI

path, cuts, n = sys.argv[1], [int(x) for x in sys.argv[2].split(",")], int(sys.argv[3])
model = sys.argv[4]
temperature = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0
top_p = float(sys.argv[6]) if len(sys.argv) > 6 else 0.95
extra = json.loads(sys.argv[7]) if len(sys.argv) > 7 else {"top_k": 64}

ev = [json.loads(l) for l in open(path) if l.strip()]
messages = []
turns = []  # list of assistant messages, for counting
results = {e["call_id"]: e for e in ev if e["type"] == "tool_result"}
user = [e for e in ev if e["type"] == "message" and e["role"] == "user"]
messages.append({"role": "user", "content": user[0]["text"]})
cur = None
for e in ev:
    if e["type"] == "tool_call":
        if cur is None or results.get(cur["tool_calls"][-1]["id"]) is not None and cur_done:
            cur = {"role": "assistant", "content": "", "tool_calls": []}
            turns.append(cur)
            messages.append(cur)
            cur_done = False
        cur["tool_calls"].append({"id": e["call_id"], "type": "function",
                                  "function": {"name": e["tool"],
                                               "arguments": json.dumps(e["args"], ensure_ascii=False)}})
    elif e["type"] == "tool_result" and cur is not None and e["call_id"] == cur["tool_calls"][-1]["id"]:
        messages.append({"role": "tool", "tool_call_id": e["call_id"],
                         "content": json.dumps(e["detail"], ensure_ascii=False)[:8000]})
        cur_done = True

print("turns rebuilt:", len(turns), "messages:", len(messages))
sys.path.insert(0, "/root/mib-project")
from mib.runner.agent_loop import TOOL_SCHEMAS  # noqa: E402

client = OpenAI(api_key="EMPTY", base_url="http://localhost:8000/v1", timeout=600, max_retries=0)
for cut in cuts:
    k = sum(1 for i, m in enumerate(messages) if m["role"] == "assistant" and
            sum(1 for t in turns[:cut + 1] if t is m))  # unused
    # messages up to and including the tool result of assistant turn `cut`
    idx = [i for i, m in enumerate(messages) if m["role"] == "assistant"][cut]
    msgs = messages[:idx + 2]
    print("\n===== cut after assistant turn", cut + 1, "(last call:", turns[cut]["tool_calls"][0]["function"]["name"],
          turns[cut]["tool_calls"][0]["function"]["arguments"][:60], ") msgs:", len(msgs))
    cnt = collections.Counter()
    for _ in range(n):
        r = client.chat.completions.create(model=model, messages=msgs, tools=TOOL_SCHEMAS,
                                           tool_choice="auto", max_tokens=8192,
                                           temperature=temperature, top_p=top_p, extra_body=extra)
        m = r.choices[0].message
        tcs = [(t.function.name, t.function.arguments) for t in (m.tool_calls or [])]
        cnt[tuple(tcs)] += 1
        print("- finish=%s reason=%r | content=%r | calls=%s | prompt_tok=%s" % (
            r.choices[0].finish_reason, (getattr(m, "reasoning_content", None) or "")[:260],
            (m.content or "")[:160], tcs, r.usage.prompt_tokens))
    print("distribution:", cnt.most_common())
