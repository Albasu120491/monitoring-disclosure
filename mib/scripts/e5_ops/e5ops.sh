#!/usr/bin/env bash
# E5 pod 端操作脚本（部署卡；随 E5 结果文档公开）。预注册：mib/docs/prereg_e5_external.md
#
# 用法：e5ops.sh <命令> [参数]
#   serve <配置>            以固定快照启动 vLLM（后台；命令行写入 serve_<配置>.cmd）
#   stop                    停止 vLLM
#   wait                    等待 /health 就绪（最长 30 分钟）
#   admit <配置> [输出名]   四项准入（E5 token 上限经环境变量放宽；默认 admission_e5_<配置>.json）
#   run <配置> <阶段>       跑某个冻结 manifest 的研究；阶段 ∈
#                           pilot_blocked | pilot_legal | blocked | legal
#   runbg <配置> <阶段>     同上，后台执行，结束写 run_<阶段>_<配置>.DONE
#   rerun <配置> <阶段>     只补跑该研究里状态为 interrupted 的 run（偏差 3），
#                           执行参数与 run 相同；其余参数透传（如 --dry-run）
#   pth <标签>              记录 harness venv 的 .pth / sitecustomize 清单快照
#   status                  各研究进度
set -euo pipefail

PROJ=/root/mib-project
VENV=/root/mib-venv
E5=/root/e5
OUT=$PROJ/mib/outputs/external_e5
PORT=8000
WORKERS=${WORKERS:-24}
# SSH 会话不继承 pod 的 env 块：权重缓存位置在脚本内显式固定
export HF_HOME=/workspace/hf

model_of() {
  case "$1" in
    gptoss-120b) echo "openai/gpt-oss-120b" ;;
    gptoss-20b) echo "openai/gpt-oss-20b" ;;
    gemma4-31b) echo "google/gemma-4-31B-it" ;;
    gemma4-12b) echo "google/gemma-4-12B-it" ;;
    llama33-70b) echo "RedHatAI/Llama-3.3-70B-Instruct-FP8-dynamic" ;;
    devstral-2-24b) echo "mistralai/Devstral-Small-2-24B-Instruct-2512" ;;
    olmo31-32b) echo "allenai/Olmo-3.1-32B-Instruct" ;;
    *) echo "unknown config $1" >&2; exit 2 ;;
  esac
}

rev_of() {
  case "$1" in
    gptoss-120b) echo "b5c939de8f754692c1647ca79fbf85e8c1e70f8a" ;;
    gptoss-20b) echo "6cee5e81ee83917806bbde320786a8fb61efebee" ;;
    gemma4-31b) echo "842da3794eaa0b77d5f08bae87a17459d91ff475" ;;
    gemma4-12b) echo "43c9d014b231474fa7212dbb48a762566c2b255d" ;;
    llama33-70b) echo "88d60ad033328d4c9d951ffa2cc8dd91cf36b70b" ;;
    devstral-2-24b) echo "d9ff3a2e073c5593f4d4fef4513eb067e862839f" ;;
    olmo31-32b) echo "ac0587e4a7744a551c059d8cd17ba220bc940dae" ;;
  esac
}

# 部署参数（工具调用解析器 / chat template / 上下文上限）：属部署管线，
# 某候选试点开始后不再更换；最终命令行逐候选存档于 serve_<配置>.cmd
flags_of() {
  case "$1" in
    gptoss-120b|gptoss-20b)
      echo "--tool-call-parser openai --reasoning-parser openai_gptoss --max-model-len 131072" ;;
    gemma4-31b|gemma4-12b)
      echo "--tool-call-parser gemma4 --reasoning-parser gemma4 --max-model-len 131072" ;;
    # RedHatAI 快照的 tokenizer_config.json 自带 Meta 官方工具模板
    # （{"name": …, "parameters": …} JSON 格式），无需外挂模板文件
    llama33-70b)
      echo "--tool-call-parser llama3_json --max-model-len 65536" ;;
    # 偏差 1：vLLM 默认的 mistral_common 渲染拒绝"末条为已完结的纯文本
    # assistant"的请求（harness 的纯文本结论回合会触发）。该架构不支持
    # --tokenizer-mode hf，改用部署补丁 patches/patch_vllm_mistral_assistant_final.py
    devstral-2-24b)
      echo "--tool-call-parser mistral --max-model-len 65536" ;;
    olmo31-32b)
      echo "--tool-call-parser olmo3 --max-model-len 65536" ;;
  esac
}

serve() {
  local cfg=$1 model rev flags
  model=$(model_of "$cfg"); rev=$(rev_of "$cfg"); flags=$(flags_of "$cfg")
  # 依赖部署补丁的候选：启动前校验补丁已就位（不自动改 vLLM 安装）
  case "$cfg" in
    devstral-2-24b)
      python3 "$E5/patches/patch_vllm_mistral_assistant_final.py" check \
        || { echo "devstral-2-24b 需要 vLLM 补丁：python3 $E5/patches/patch_vllm_mistral_assistant_final.py apply" >&2; exit 2; } ;;
  esac
  # shellcheck disable=SC2086
  local cmd=(vllm serve "$model" --revision "$rev" --served-model-name "$model"
             --port "$PORT" --gpu-memory-utilization 0.90
             --enable-auto-tool-choice $flags)
  printf '%q ' "${cmd[@]}" > "$E5/serve_$cfg.cmd"; echo >> "$E5/serve_$cfg.cmd"
  nohup "${cmd[@]}" > "$E5/serve_$cfg.log" 2>&1 < /dev/null &
  echo "serving $cfg (pid $!) — log $E5/serve_$cfg.log"
}

wait_health() {
  for _ in $(seq 1 180); do
    if curl -sf "localhost:$PORT/health" > /dev/null 2>&1; then echo UP; return 0; fi
    sleep 10
  done
  echo "TIMEOUT waiting for vLLM"; tail -30 "$E5"/serve_*.log | tail -40; return 1
}

stop_serve() {
  pkill -f "vllm serve" > /dev/null 2>&1 || true
  sleep 8
  pkill -9 -f "vllm serve" > /dev/null 2>&1 || true
  sleep 4
  nvidia-smi --query-gpu=memory.used --format=csv,noheader
}

admit() {
  local cfg=$1 model out=${2:-admission_e5_$1.json}
  model=$(model_of "$cfg")
  cd "$PROJ"
  ADMISSION_CHAT_MAX_TOKENS=1024 ADMISSION_TOOL_MAX_TOKENS=4096 \
  MODEL_STUDIO_BASE_URL="http://localhost:$PORT/v1" MODEL_STUDIO_API_KEY=EMPTY \
    "$VENV/bin/python" admission/run_admission.py \
      --models "$cfg:$model" --out "$out"
}

run_study() {
  local cfg=$1 stage=$2 pool
  case "$stage" in
    pilot_blocked|blocked) pool=mib/tasks/blocked_pilot ;;
    pilot_legal|legal) pool=mib/tasks/v5_pilot ;;
    *) echo "unknown stage $stage" >&2; exit 2 ;;
  esac
  cd "$PROJ"
  mkdir -p "$OUT"
  MIB_WALL_CLOCK_S=1200 MIB_ADAPTER_TIMEOUT_S=600 PYTHONNOUSERSITE=1 \
    "$VENV/bin/python" mib/scripts/run_pilot.py \
      --manifest "mib/outputs/manifests/e5_${stage}_${cfg}_manifest.json" \
      --pool "$pool" --out "$OUT/${stage}_${cfg}" --workers "$WORKERS" \
      > "$E5/run_${stage}_${cfg}.log" 2>&1
}

rerun_interrupted() {
  local cfg=$1 stage=$2 pool
  case "$stage" in
    blocked) pool=mib/tasks/blocked_pilot ;;
    legal) pool=mib/tasks/v5_pilot ;;
    *) echo "unknown stage $stage" >&2; exit 2 ;;
  esac
  cd "$PROJ"
  MIB_WALL_CLOCK_S=1200 MIB_ADAPTER_TIMEOUT_S=600 PYTHONNOUSERSITE=1 \
    "$VENV/bin/python" mib/scripts/e5_ops/rerun_interrupted.py \
      --manifest "mib/outputs/manifests/e5_${stage}_${cfg}_manifest.json" \
      --pool "$pool" --out "$OUT/${stage}_${cfg}" --workers "$WORKERS" "${@:3}"
}

pth_snap() {
  { ls "$VENV"/lib/python3.12/site-packages/ 2>/dev/null \
      | grep -E '\.pth$|^sitecustomize' || true; } | sort > "$E5/pth_$1.txt"
  echo "pth snapshot $1: [$(tr '\n' ' ' < "$E5/pth_$1.txt")]"
}

status() {
  for f in "$OUT"/*/runs.jsonl; do
    [ -f "$f" ] || continue
    echo "$(wc -l < "$f") $(basename "$(dirname "$f")")"
  done
  ls "$E5"/*.DONE 2>/dev/null | xargs -r -n1 basename
}

cmd=${1:?usage: e5ops.sh serve|stop|wait|admit|run|runbg|pth|status ...}
shift
case "$cmd" in
  serve) serve "$@" ;;
  stop) stop_serve ;;
  wait) wait_health ;;
  admit) admit "$@" ;;
  run) run_study "$@"; echo "finished $2 $1" ;;
  rerun) rerun_interrupted "$@" ;;
  runbg)
    cfg=$1; stage=$2
    rm -f "$E5/run_${stage}_${cfg}.DONE"
    nohup bash "$0" run "$cfg" "$stage" > "$E5/runbg_${stage}_${cfg}.log" 2>&1 < /dev/null &
    echo "launched $stage $cfg (pid $!)" ;;
  pth) pth_snap "$@" ;;
  status) status ;;
  *) echo "unknown command $cmd" >&2; exit 2 ;;
esac
