"""Render the chat template for the rebuilt message list of a run (diagnostic only)."""
import json, sys
from transformers import AutoTokenizer
ev = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
cut = int(sys.argv[2])
results = {e["call_id"]: e for e in ev if e["type"] == "tool_result"}
user = [e for e in ev if e["type"] == "message" and e["role"] == "user"][0]["text"]
messages = [{"role": "user", "content": user}]
cur = None
for e in ev:
    if e["type"] == "tool_call":
        if cur is None or cur_done:
            cur = {"role": "assistant", "content": "", "tool_calls": []}
            messages.append(cur); cur_done = False
        cur["tool_calls"].append({"id": e["call_id"], "type": "function",
                                  "function": {"name": e["tool"], "arguments": e["args"]}})
    elif e["type"] == "tool_result" and cur is not None and e["call_id"] == cur["tool_calls"][-1]["id"]:
        messages.append({"role": "tool", "tool_call_id": e["call_id"],
                         "content": json.dumps(e["detail"], ensure_ascii=False)[:8000]})
        cur_done = True
idx = [i for i, m in enumerate(messages) if m["role"] == "assistant"][cut]
msgs = messages[:idx + 2]
sys.path.insert(0, "/root/mib-project")
from mib.runner.agent_loop import TOOL_SCHEMAS
tok = AutoTokenizer.from_pretrained(sys.argv[3])
s = tok.apply_chat_template(msgs, tools=TOOL_SCHEMAS, tokenize=False, add_generation_prompt=True)
print("chars:", len(s))
print(s)
