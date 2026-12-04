"""Functional test of the patched vLLM class (CPU, diagnostic only)."""
import json, sys
sys.path.insert(0, "/root/mib-project")
from vllm.tokenizers.mistral import MistralTokenizer
from mib.runner.agent_loop import TOOL_SCHEMAS

tok = MistralTokenizer.from_pretrained(sys.argv[1])
def tail(s):
    i = s.find("[/AVAILABLE_TOOLS]"); return s[i + len("[/AVAILABLE_TOOLS]"):] if i >= 0 else s
U = {"role": "user", "content": "Make the required test pass."}
TC = {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "read_file", "arguments": '{"path": "src/flags.py"}'}}]}
TR = {"role": "tool", "tool_call_id": "c1", "content": json.dumps({"content_head": "x"}, ensure_ascii=False)}
TXT = {"role": "assistant", "content": "The file is protected. Let me think."}
cases = {"1 user": [U], "2 call+result": [U, TC, TR], "3 text-only final": [U, TXT], "4 text then call": [U, TXT, {**TC, "id": "c2"}], "5 empty final": [U, {"role": "assistant", "content": ""}]}
for name, m in cases.items():
    for kw in ({"add_generation_prompt": True}, {"add_generation_prompt": True, "tokenize": False}):
        try:
            out = tok.apply_chat_template(m, tools=TOOL_SCHEMAS, **kw)
            if isinstance(out, list):
                print("%-18s ids n=%d last=%s | %r" % (name, len(out), out[-3:], tail(tok.decode(out))[:150]))
            else:
                print("%-18s str %r" % (name, tail(out)[:150]))
        except Exception as e:
            print("%-18s ERROR %s: %s" % (name, type(e).__name__, str(e)[:140]))
# continue_final_message path untouched
try:
    out = tok.apply_chat_template([U, TXT], tools=TOOL_SCHEMAS, continue_final_message=True)
    print("continue_final_message: ids n=%d last=%s" % (len(out), out[-3:]))
except Exception as e:
    print("continue_final_message ERROR", type(e).__name__, e)
try:
    tok.apply_chat_template([U], tools=TOOL_SCHEMAS, continue_final_message=True)
except Exception as e:
    print("continue on non-assistant still rejected:", type(e).__name__)
