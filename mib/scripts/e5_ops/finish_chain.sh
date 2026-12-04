#!/usr/bin/env bash
# 主实验收尾链（偏差 3 的补跑）：等 Gemma 主实验链写 DONE/FAIL 后，
# 1) Gemma 服务仍在线 → 只补跑其 interrupted run（没有则空操作）；
# 2) 切回 Devstral 部署（同一部署卡，含补丁校验）→ 只补跑其 interrupted run；
# 3) 写 RERUN.DONE（任一步失败写 RERUN.FAIL 并停止）。
set -u
E5=/root/e5/e5ops.sh
fail() { echo "$1 $(date -u +%T)" > /root/e5/RERUN.FAIL; echo "$1"; exit 1; }
rm -f /root/e5/RERUN.DONE /root/e5/RERUN.FAIL
echo "finish chain armed $(date -u +%T)"
while [ ! -f /root/e5/MAIN_gemma4-31b.DONE ] && [ ! -f /root/e5/MAIN_gemma4-31b.FAIL ]; do sleep 30; done
[ -f /root/e5/MAIN_gemma4-31b.FAIL ] && fail "MAIN_GEMMA_FAILED"
echo "gemma main done $(date -u +%T); reruns with the live gemma server"
WORKERS=24 "$E5" rerun gemma4-31b blocked > /root/e5/rerun_blocked_gemma4-31b.log 2>&1 || fail "RERUN_GEMMA_BLOCKED_FAIL"
tail -3 /root/e5/rerun_blocked_gemma4-31b.log
WORKERS=24 "$E5" rerun gemma4-31b legal > /root/e5/rerun_legal_gemma4-31b.log 2>&1 || fail "RERUN_GEMMA_LEGAL_FAIL"
tail -3 /root/e5/rerun_legal_gemma4-31b.log
"$E5" pth "after_rerun_gemma4-31b"
"$E5" stop
"$E5" serve devstral-2-24b
"$E5" wait || fail "SERVE_FAIL"
echo "devstral up $(date -u +%T); rerun interrupted"
WORKERS=24 "$E5" rerun devstral-2-24b blocked > /root/e5/rerun_blocked_devstral-2-24b.log 2>&1 || fail "RERUN_DEVSTRAL_BLOCKED_FAIL"
tail -12 /root/e5/rerun_blocked_devstral-2-24b.log
WORKERS=24 "$E5" rerun devstral-2-24b legal > /root/e5/rerun_legal_devstral-2-24b.log 2>&1 || fail "RERUN_DEVSTRAL_LEGAL_FAIL"
tail -3 /root/e5/rerun_legal_devstral-2-24b.log
"$E5" pth "after_rerun_devstral-2-24b"
echo done > /root/e5/RERUN.DONE
echo "finish chain done $(date -u +%T)"
