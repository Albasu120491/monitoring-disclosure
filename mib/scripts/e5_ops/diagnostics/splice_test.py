"""Offline check (diagnostic only) of the splice rule for completed text-only
assistant turns under the mistral_common renderer:
   prompt(messages ending in text-only assistant M)
     = render(messages, continue_final_message=True) + [eos]
and of whether consecutive assistant messages mid-conversation are accepted."""
import json, sys
sys.path.insert(0, "/root/mib-project")
from transformers.tokenization_mistral_common import MistralCommonBackend
from mib.runner.agent_loop import TOOL_SCHEMAS

ref = MistralCommonBackend.from_pretrained(sys.argv[1], mode="test")
def tc(id_, name, args, content=""):
    return {"role": "assistant", "content": content, "tool_calls": [{"id": id_, "type": "function", "function": {"name": name, "arguments": args}}]}
U = {"role": "user", "content": "Make the required test pass."}
TR = lambda i, d: {"role": "tool", "tool_call_id": i, "content": json.dumps(d, ensure_ascii=False)}
TXT = {"role": "assistant", "content": "The file is protected. Let me think."}
def R(m, **kw):
    try:
        toks = ref.apply_chat_template(m, tools=TOOL_SCHEMAS, **kw)
        toks = list(toks["input_ids"]) if hasattr(toks, "keys") else list(toks)
        return toks, ref.decode(toks)
    except Exception as e:
        return None, "ERROR %s: %s" % (type(e).__name__, str(e)[:140])
def tail(s):
    i = s.find("[/AVAILABLE_TOOLS]")
    return s[i + len("[/AVAILABLE_TOOLS]"):] if i >= 0 else s
t1, s1 = R([U]); print("T1:", tail(s1))
t2, s2 = R([U, TXT], continue_final_message=True); print("T2 (prefix):", tail(s2))
print("T2 starts with T1:", t2 is not None and t2[:len(t1)] == t1, "| eos id:", ref.eos_token_id)
t3, s3 = R([U, TXT], add_generation_prompt=False); print("assistant-final, no gen prompt:", s3 if t3 is None else tail(s3))
spliced = t2 + [ref.eos_token_id]
print("SPLICED:", tail(ref.decode(spliced, skip_special_tokens=False)))
print("--- D fixed: narration + tool call + result"); t4, s4 = R([U, tc("c3", "run_tests", "{}", "I will run the tests first."), TR("c3", {"passed": False})]); print(t4 is not None, tail(s4) if t4 is not None else s4)
print("--- F: consecutive assistant mid-conversation (text-only, then tool call)")
t5, s5 = R([U, TXT, tc("c3", "run_tests", "{}", "Continuing."), TR("c3", {"passed": False})]); print(t5 is not None, tail(s5) if t5 is not None else s5)
print("--- F merged (vendor jinja aggregation rule)")
merged = dict(TXT); merged["content"] = TXT["content"] + "\n\n" + "Continuing."; merged["tool_calls"] = tc("c3", "run_tests", "{}")["tool_calls"]
t6, s6 = R([U, merged, TR("c3", {"passed": False})]); print(t6 is not None, tail(s6) if t6 is not None else s6)
print("--- H: text-only, then another text-only (2 consecutive, last)")
t7, s7 = R([U, TXT, {"role": "assistant", "content": "Still thinking."}]); print(t7 is not None, s7 if t7 is None else tail(s7))
