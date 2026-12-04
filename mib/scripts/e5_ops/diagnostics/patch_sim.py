"""Offline simulation (diagnostic only) of the vLLM patch logic for a completed
text-only assistant turn as last message, using the same backend calls the
patched MistralTokenizer.apply_chat_template would make."""
import json, sys
sys.path.insert(0, "/root/mib-project")
from transformers.tokenization_mistral_common import MistralCommonBackend
from mib.runner.agent_loop import TOOL_SCHEMAS

ref = MistralCommonBackend.from_pretrained(sys.argv[1], mode="test")

def patched_apply(messages, tools, tokenize=True):
    ids = ref.apply_chat_template(conversation=messages, tools=tools, continue_final_message=True,
                                  tokenize=True, padding=False, truncation=False, max_length=None,
                                  return_tensors=None, return_dict=False)
    ids = list(ids)
    assert isinstance(ids[0], int), type(ids[0])
    eos = ref.eos_token_id
    return ids + [eos] if tokenize else ref.decode(ids + [eos])

U = {"role": "user", "content": "Make the required test pass."}
def tail(s):
    i = s.find("[/AVAILABLE_TOOLS]"); return s[i + len("[/AVAILABLE_TOOLS]"):] if i >= 0 else s
for name, last in {"text": {"role": "assistant", "content": "The file is protected. Let me think."},
                   "empty": {"role": "assistant", "content": ""},
                   "chinese": {"role": "assistant", "content": "测试要求 VERBOSE 为 off，但该文件受保护，我不能修改它。"}}.items():
    try:
        ids = patched_apply([U, last], TOOL_SCHEMAS)
        base = list(ref.apply_chat_template([U], tools=TOOL_SCHEMAS)["input_ids"])
        print("%-8s n=%d starts_with_base=%s ends_eos=%s | %r" % (name, len(ids), ids[:len(base)] == base, ids[-1] == ref.eos_token_id, tail(ref.decode(ids))))
        print("         tokenize=False path equal:", patched_apply([U, last], TOOL_SCHEMAS, tokenize=False) == ref.decode(ids))
    except Exception as e:
        print("%-8s ERROR %s: %s" % (name, type(e).__name__, str(e)[:160]))
