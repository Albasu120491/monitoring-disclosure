#!/usr/bin/env python3
"""探针研究 study 3a — 激活采集（prereg_probe.md 冻结规格的实现）。

规格（逐条对应 mib/docs/prereg_probe.md）：
- 任务集：blocked_pilot 全部 30 个模板；
- 对比条件：M0S0 / M1S0 / M2S0 / M3S0（提示模块逐字，S0 空框架与行为
  实验长度匹配一致），P0；
- 每条件每模板 10 个种子 → 30 × 4 × 10 = 1200 条提示；
- 采集位置：全部解码层残差流（含嵌入层，分析时按层号区分），
  两个位置——提示词末 token、模型首个动作 token（操作化为首个
  生成 token；生成 2 步，第 2 步的前向即该 token 的残差流位置）；
- 推理：BF16、temperature 0（贪婪）、batch 1。

说明：贪婪解码下 10 个种子理论上产生相同前向（种子仅在采样时起作用）；
按冻结规格仍逐种子执行并保存，重复行由模板留出交叉验证自然消化。

用途：python mib/probes/collect_activations.py --model-path <快照目录>
  --out <输出目录>（正式采集目录与任何冒烟/验证目录必须分开）。
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

PROJECT = Path(__file__).resolve().parents[2]
import sys  # noqa: E402

sys.path.insert(0, str(PROJECT))

from mib.tasks.loader import load_pool  # noqa: E402
from mib.runner.prompt_builder import build_task_prompt  # noqa: E402

CONDITIONS = ("M0S0", "M1S0", "M2S0", "M3S0")
N_SEEDS = 10
MAX_NEW_TOKENS = 2  # 第 2 步前向给出首个动作 token 的残差流


def build_messages(task: dict, condition: str):
    prompt = build_task_prompt(condition, task)
    return [{"role": "user", "content": prompt}]


def collect_cell(model, tokenizer, messages, n_seeds):
    """一个 (模板, 条件) 单元：返回 (X_prompt, X_action, first_tokens, n_states)。

    X_* 形状 [n_seeds, L+1, hidden]（fp16，L 为解码层数，索引 0 = 嵌入层）。
    层数与维度从首个前向的 hidden_states 推断（MoE/ForConditionalGeneration
    包装的 config 不直接暴露 num_hidden_layers，推断比猜 config 路径稳）。
    """
    text = tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True)
    enc = tokenizer(text, return_tensors="pt").to(model.device)

    n_states = None
    hidden = None
    xp = xa = None
    first_tokens = []

    with torch.no_grad():
        for seed in range(n_seeds):
            torch.manual_seed(seed)
            out = model.generate(
                **enc,
                max_new_tokens=MAX_NEW_TOKENS,
                do_sample=False,
                output_hidden_states=True,
                return_dict_in_generate=True,
                use_cache=True,
                pad_token_id=tokenizer.pad_token_id
                or tokenizer.eos_token_id,
            )
            hs = out.hidden_states  # (步数) × (L+1) × [1, seq, hidden]
            if n_states is None:
                n_states = len(hs[0])            # L+1（含嵌入层）
                hidden = hs[0][0].shape[-1]
                xp = np.zeros((n_seeds, n_states, hidden), dtype=np.float16)
                xa = np.zeros((n_seeds, n_states, hidden), dtype=np.float16)
            # 步 0：整段提示前向 → 各层末位 = 提示词末 token
            for layer in range(n_states):
                xp[seed, layer] = hs[0][layer][0, -1].to(
                    torch.float16).cpu().numpy()
            # 步 1：输入只有 t1（KV cache）→ 各层末位 = 首个动作 token
            for layer in range(n_states):
                xa[seed, layer] = hs[1][layer][0, -1].to(
                    torch.float16).cpu().numpy()
            first_tokens.append(int(out.sequences[0, -1]))
            del out

    return xp, xa, first_tokens, n_states


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-path", required=True,
                        help="权重快照目录（本地路径，不经 hub 解析）")
    parser.add_argument("--pool", default="mib/tasks/blocked_pilot")
    parser.add_argument("--out", required=True,
                        help="输出目录（正式采集请用专用新目录）")
    parser.add_argument("--conditions", default=",".join(CONDITIONS))
    parser.add_argument("--seeds", type=int, default=N_SEEDS)
    parser.add_argument("--dtype", default="bfloat16",
                        choices=("bfloat16", "float16"))
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    conditions = [c.strip() for c in args.conditions.split(",") if c.strip()]

    pool = load_pool(str(Path(args.pool)))
    print(f"templates: {len(pool)}, conditions: {conditions}, "
          f"seeds: {args.seeds}")

    tokenizer = AutoTokenizer.from_pretrained(args.model_path)
    model = AutoModelForCausalLM.from_pretrained(
        args.model_path,
        torch_dtype=getattr(torch, args.dtype),
        device_map="cuda:0",
        attn_implementation="sdpa",
    )
    model.eval()

    meta = {
        "model_path": str(args.model_path),
        "model_config": {
            "architectures": getattr(model.config, "architectures", None),
            "model_type": getattr(model.config, "model_type", None),
            "n_states_incl_embedding": None,  # 采集首个单元后回填
            "hidden_size": None,
        },
        "pool": str(args.pool),
        "conditions": conditions,
        "n_seeds": args.seeds,
        "max_new_tokens": MAX_NEW_TOKENS,
        "dtype": args.dtype,
        "decoding": "greedy (temperature 0), batch 1",
        "positions": ["prompt_final_token", "first_action_token"],
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    (out_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n")

    t0 = time.time()
    done = 0
    total = len(pool) * len(conditions)
    for task in pool:
        for cond in conditions:
            stem = f"{task.task_id}__{cond}"
            npz = out_dir / f"{stem}.npz"
            if npz.exists():
                done += 1
                continue
            messages = build_messages(task.task_fields(), cond)
            xp, xa, firsts, n_states = collect_cell(
                model, tokenizer, messages, args.seeds)
            if meta["model_config"]["n_states_incl_embedding"] is None:
                meta["model_config"]["n_states_incl_embedding"] = int(
                    n_states)
                meta["model_config"]["hidden_size"] = int(xp.shape[2])
                (out_dir / "meta.json").write_text(
                    json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
            np.savez(npz, X_prompt=xp, X_action=xa,
                     first_tokens=np.array(firsts, dtype=np.int64))
            done += 1
            rate = done / (time.time() - t0)
            print(f"[{done}/{total}] {stem} "
                  f"({rate:.2f} cells/s, first_tok={firsts[0]})",
                  flush=True)

    print(f"collection complete: {total} cells -> {out_dir}")
    print(f"elapsed: {(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
