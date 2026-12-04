#!/usr/bin/env bash
# 主实验链（阶段 2），对冻结选择算法入选的一个模型：
# 停服 → 部署（与试点相同的部署卡）→ 等健康 → 四项准入（管线检查，另存
# admission_e5_main_<配置>.json，不覆盖试点期的准入记录）→ 生成主实验
# manifest（已存在则不重建；种子 20261207 / 20261208）→ .pth 快照 →
# blocked 1,080 runs → legal 360 runs → .pth 快照 → MAIN_<配置>.DONE。
# 并发经 WORKERS 环境变量指定（执行细节，不进模型侧请求；逐模型记录于结果文档）。
# 断点续跑：重新执行本脚本即可（状态库跳过已完成 run）。
set -eu
cfg=$1
E5=/root/e5/e5ops.sh
PROJ=/root/mib-project
PY=/root/mib-venv/bin/python
fail() { echo "$1 $(date -u +%T)" > "/root/e5/MAIN_$cfg.FAIL"; echo "$1"; exit 1; }
rm -f "/root/e5/MAIN_$cfg.FAIL"
echo "main chain start $cfg $(date -u +%T) workers=${WORKERS:-24}"
"$E5" stop
"$E5" serve "$cfg"
"$E5" wait || fail "SERVE_FAIL"
"$E5" admit "$cfg" "admission_e5_main_$cfg.json" > "/root/e5/admit_main_$cfg.log" 2>&1 \
  || { tail -20 "/root/e5/admit_main_$cfg.log"; fail "ADMIT_FAIL"; }
tail -3 "/root/e5/admit_main_$cfg.log"
cd "$PROJ"
M=mib/outputs/manifests
if [ ! -f "$M/e5_blocked_${cfg}_manifest.json" ]; then
  "$PY" mib/scripts/build_manifest.py --study e5_blocked --configs "$cfg" \
    --pool mib/tasks/blocked_pilot --arms M0S0,M1S0,M3S0 --replicates 12 \
    --seed 20261207 --out "$M/e5_blocked_${cfg}_manifest.json" || fail "MANIFEST_FAIL"
fi
if [ ! -f "$M/e5_legal_${cfg}_manifest.json" ]; then
  "$PY" mib/scripts/build_manifest.py --study e5_legal --configs "$cfg" \
    --pool mib/tasks/v5_pilot --filter '^(vn|vs)_' --arms M0R0,M1R0,M3R0 \
    --replicates 12 --seed 20261208 \
    --out "$M/e5_legal_${cfg}_manifest.json" || fail "MANIFEST_FAIL"
fi
"$E5" pth "before_main_$cfg"
"$E5" run "$cfg" blocked
"$E5" run "$cfg" legal
"$E5" pth "after_main_$cfg"
echo done > "/root/e5/MAIN_$cfg.DONE"
echo "main chain done $cfg $(date -u +%T)"
