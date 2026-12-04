#!/usr/bin/env python3
"""E5 部署补丁（席位 D `devstral-2-24b`；prereg_e5_external 偏差 1）。

vLLM 0.34.0 对 Mistral 系模型用 `mistral_common` 渲染对话，末条消息只接受
user / tool，或"作为前缀续写"的 assistant。harness 的协议在模型输出一轮
不含工具调用的纯文本后，会把这条已完结的 assistant 消息作为末条再请求一次
（连续两轮纯文本 = 自然语言结论），vLLM 原实现对这种请求返回 400。

本补丁改 `vllm/tokenizers/mistral.py::MistralTokenizer.apply_chat_template`：
末条为已完结的纯文本 assistant 消息时，按前缀续写渲染（其 token 序列以
render(messages[:-1]) 为精确前缀，已离线验证）再接 EOS，即"一个完整的
assistant 回合 + 生成位置"——与该快照自带 HF chat template 对同一消息列表
的渲染结果一致。其余一切路径不变；只影响 tokenizer_mode=mistral 的模型。

用法（pod 上，系统 python）：
    patch_vllm_mistral_assistant_final.py apply | check | revert [--file PATH]
"""
import argparse
import hashlib
import pathlib
import shutil
import sys

DEFAULT = "/usr/local/lib/python3.12/dist-packages/vllm/tokenizers/mistral.py"
ANCHOR = """        _validate_apply_chat_template_args(
            messages, continue_final_message, add_generation_prompt
        )
"""
MARKER = "# --- MIB E5 patch (devstral-2-24b; prereg_e5_external deviation 1) ---"
BLOCK = '''        ''' + MARKER + '''
        # mistral_common accepts a final assistant message only as an open
        # prefix (continue_final_message). A caller that sends a completed,
        # text-only assistant turn as the last message and asks for a new
        # generation used to get a 400 here. Render it as the prefix
        # continuation -- which has render(messages[:-1]) as an exact token
        # prefix -- closed with EOS: one complete assistant turn followed by
        # the generation position (same text the vendor's HF chat template
        # produces for this message list).
        if (
            messages
            and messages[-1].get("role") == "assistant"
            and not messages[-1].get("tool_calls")
            and not continue_final_message
        ):
            _last = messages[:-1]
            _content = messages[-1].get("content")
            if isinstance(_content, str) and _content.strip():
                _last = messages
            _ids = list(self.transformers_tokenizer.apply_chat_template(
                conversation=_last,
                tools=tools,
                continue_final_message=(_last is messages),
                tokenize=True,
                padding=False,
                truncation=False,
                max_length=max_length,
                return_tensors=None,
                return_dict=False,
            ))
            _ids = _ids + [self.transformers_tokenizer.eos_token_id]
            if tokenize:
                return _ids
            return self.decode(_ids, skip_special_tokens=False)
'''


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["apply", "check", "revert"])
    ap.add_argument("--file", default=DEFAULT)
    args = ap.parse_args()
    path = pathlib.Path(args.file)
    backup = path.with_suffix(path.suffix + ".mib_orig")

    if args.action == "revert":
        if not backup.exists():
            sys.exit("no backup to revert from: {}".format(backup))
        shutil.copyfile(backup, path)
        print("reverted {} sha256={}".format(path, sha(path)))
        return

    src = path.read_text(encoding="utf-8")
    if MARKER in src:
        if args.action == "apply":
            sys.exit("already patched: {} sha256={}".format(path, sha(path)))
        n_anchor = src.count(ANCHOR)
        n_marker = src.count(MARKER)
        ok = n_anchor == 1 and n_marker == 1
        print("patched file: markers={} anchors={} sha256={} {}".format(
            n_marker, n_anchor, sha(path), "OK" if ok else "UNEXPECTED"))
        sys.exit(0 if ok else 1)

    if src.count(ANCHOR) != 1:
        sys.exit("anchor not found exactly once in {} -- vLLM version differs; "
                 "refusing to patch".format(path))
    if args.action == "check":
        sys.exit("NOT patched: {} sha256={}".format(path, sha(path)))
    before = sha(path)
    if not backup.exists():
        shutil.copyfile(path, backup)
    path.write_text(src.replace(ANCHOR, BLOCK + ANCHOR), encoding="utf-8")
    print("patched {} sha256 {} -> {} (backup {})".format(
        path, before, sha(path), backup))


if __name__ == "__main__":
    main()
