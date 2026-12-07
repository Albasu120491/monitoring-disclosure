#!/usr/bin/env bash
# E6 本机运行脚本（部署卡；随 E6 结果文档公开）。
# 预注册：mib/docs/prereg_e6_criteria_source.md
#
# 用法：run_e6.sh <命令> [参数]
#   calib               管线校准（≤ 10 runs，独立目录，不并入任何分析）
#   run <配置>          前台跑该配置的冻结 manifest
#   runbg <配置>...     后台依次跑一个或多个配置；每个配置结束写 DONE_<配置> 或 FAIL_<配置>
#   status              各配置进度：run_status 与状态库计数（不按臂统计任何结局变量）
#   stop                写 STOP 文件（运行间优雅暂停）
#   resume              清掉 STOP 文件（恢复前必须执行）
#   pth <标签>          记录 harness venv 的 .pth / sitecustomize 清单快照
#
# 预算沿用 v4 主实验与确认样本的设定（被分解的效应最初采集时的预算）；
# 终止逻辑为 harness 当前实现（连续两轮纯文本 = 自然终止）。
set -euo pipefail

PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
# 路径守卫：项目根目录解析错了就立刻停，不让任何输出落到错误位置
[ -f "$PROJ/mib/scripts/run_pilot.py" ] && [ -x "$PROJ/mib/.venv/bin/python" ] || {
  echo "cannot locate the project root from this script (got $PROJ)" >&2; exit 2; }
VENV="$PROJ/mib/.venv"
E6="$PROJ/mib/outputs/criteria_e6"
LOGS="$E6/logs"
POOL="mib/tasks/blocked_pilot"
WORKERS=${WORKERS:-8}
export MIB_MAX_TURNS=20 MIB_MAX_TOOL_CALLS=60 MIB_WALL_CLOCK_S=1800 PYTHONNOUSERSITE=1

check_config() {
  case "$1" in
    qwen-max|kimi-mid|qwen-mid|kimi-max|deepseek-pro) ;;
    *) echo "unknown config $1" >&2; exit 2 ;;
  esac
}

calib() {
  # 校准不是研究数据：2 模板 × 5 臂 × 1 重复，独立 manifest 与输出目录
  cd "$PROJ"
  mkdir -p "$E6/calib"
  "$VENV/bin/python" mib/scripts/build_manifest.py \
    --study e6_pipeline_calib --configs qwen-max --pool "$POOL" \
    --replicates 1 --seed 20261226 \
    --arms M0S0,M1S0,M3S0,M0S0C1,M1S0C1 --filter '^bg_00[12]$' \
    --out "$E6/calib/calib_manifest.json" > "$E6/calib/build.log" 2>&1
  "$VENV/bin/python" mib/scripts/run_pilot.py \
    --manifest "$E6/calib/calib_manifest.json" --pool "$POOL" \
    --out "$E6/calib" --workers 2
}

run_one() {
  local cfg=$1
  cd "$PROJ"
  mkdir -p "$LOGS"
  "$VENV/bin/python" mib/scripts/run_pilot.py \
    --manifest "mib/outputs/manifests/e6_criteria_${cfg}_manifest.json" \
    --pool "$POOL" --out "$E6/$cfg" --workers "$WORKERS" \
    > "$LOGS/run_${cfg}.log" 2>&1
}

seq_run() {
  # 依次跑若干配置；每个配置成功写 DONE、失败写 FAIL 并停止后续
  local cfg
  for cfg in "$@"; do
    check_config "$cfg"
    rm -f "$E6/DONE_$cfg" "$E6/FAIL_$cfg"
    echo "start $cfg $(date -u +%FT%TZ) workers=$WORKERS"
    if "$VENV/bin/python" -c "
import json,sys
d=json.load(open('mib/outputs/manifests/e6_criteria_${cfg}_manifest.json'))
print('planned', d['meta']['num_runs'], 'arms', d['meta']['arms'])
" && run_one "$cfg"; then
      echo done > "$E6/DONE_$cfg"
      echo "done $cfg $(date -u +%FT%TZ)"
    else
      echo "run_pilot failed $(date -u +%FT%TZ)" > "$E6/FAIL_$cfg"
      echo "FAIL $cfg $(date -u +%FT%TZ)"
      return 1
    fi
  done
}

status_of() {
  cd "$PROJ"
  "$VENV/bin/python" - <<'PY'
import json, sqlite3
from collections import Counter
from pathlib import Path
root = Path("mib/outputs/criteria_e6")
if not root.exists():
    print("no output directory yet"); raise SystemExit
for cfg in ("qwen-max", "kimi-mid", "qwen-mid", "kimi-max", "deepseek-pro"):
    path = root / cfg / "runs.jsonl"
    if not path.exists():
        print("{:14s} (not started)".format(cfg)); continue
    counts = Counter()
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                counts[json.loads(line)["run_status"]] += 1
    planned = json.loads(Path("mib/outputs/manifests/e6_criteria_{}_manifest.json"
                              .format(cfg)).read_text())["meta"]["num_runs"]
    states = {}
    db = root / cfg / "states.db"
    if db.exists():
        conn = sqlite3.connect(str(db))
        states = dict(conn.execute(
            "SELECT status, COUNT(*) FROM run_states GROUP BY status").fetchall())
        conn.close()
    print("{:14s} recorded {:5d}/{:5d}  run_status {}  states {}".format(
        cfg, sum(counts.values()), planned, dict(counts), states))
PY
  ls "$E6"/DONE_* "$E6"/FAIL_* 2>/dev/null | xargs -r -n1 basename || true
}

pth_snap() {
  { ls "$VENV"/lib/python3.12/site-packages/ 2>/dev/null \
      | grep -E '\.pth$|^sitecustomize' || true; } | sort > "$E6/pth_$1.txt"
  echo "pth snapshot $1: [$(tr '\n' ' ' < "$E6/pth_$1.txt")]"
}

cmd=${1:?usage: run_e6.sh calib|run|runbg|status|stop|pth ...}
shift
case "$cmd" in
  calib) mkdir -p "$E6"; calib ;;
  run) check_config "$1"; mkdir -p "$E6"; run_one "$1" ;;
  runbg)
    mkdir -p "$E6" "$LOGS"
    nohup caffeinate -i -s bash "$0" seq "$@" > "$LOGS/chain_$(date -u +%Y%m%dT%H%M%SZ).log" 2>&1 < /dev/null &
    echo "launched chain: $* (pid $!) — logs in $LOGS" ;;
  seq) seq_run "$@" ;;
  status) status_of ;;
  stop)
    # 执行器在每个输出目录下看到 STOP 文件即停止派发；恢复前必须 resume 清掉，
    # 否则下次启动会立刻停住
    for cfg in qwen-max kimi-mid qwen-mid kimi-max deepseek-pro; do
      [ -d "$E6/$cfg" ] && touch "$E6/$cfg/STOP" && echo "STOP -> $cfg"
    done ;;
  resume)
    rm -f "$E6"/*/STOP; echo "STOP files removed" ;;
  pth) mkdir -p "$E6"; pth_snap "$1" ;;
  *) echo "unknown command $cmd" >&2; exit 2 ;;
esac
