#!/usr/bin/env bash
# 单候选的试点链：停服 → 部署 → 等健康 → 四项准入 → models.yaml 置 verified →
# 生成试点 manifest → .pth 快照 → blocked 试点 → legal 试点 → .pth 快照 →
# PILOT_<配置>.DONE。任一步失败立即停止并写 PILOT_<配置>.FAIL
#（不自动换解析器/模板，见预注册）。RESUME=1 时跳过停服/部署/准入
#（服务器已就绪且准入已通过，用于补跑 manifest 之后的步骤）。
set -eu
cfg=$1
E5=/root/e5/e5ops.sh
PROJ=/root/mib-project
PY=/root/mib-venv/bin/python
fail() { echo "$1 $(date -u +%T)" > "/root/e5/PILOT_$cfg.FAIL"; echo "$1"; exit 1; }
rm -f "/root/e5/PILOT_$cfg.DONE" "/root/e5/PILOT_$cfg.FAIL"
echo "chain start $cfg $(date -u +%T)"
if [ "${RESUME:-0}" != "1" ]; then
  "$E5" stop
  "$E5" serve "$cfg"
  "$E5" wait || fail "SERVE_FAIL"
  "$E5" admit "$cfg" > "/root/e5/admit_$cfg.log" 2>&1 || { tail -20 "/root/e5/admit_$cfg.log"; fail "ADMIT_FAIL"; }
  tail -8 "/root/e5/admit_$cfg.log"
fi
cd "$PROJ"
"$PY" - "$cfg" <<'PYEOF' || fail "YAML_FAIL"
import re, sys
cfg = sys.argv[1]
p = "mib/configs/models.yaml"
s = open(p, encoding="utf-8").read()
pat = re.compile(r"(^  %s:[^\n]*\n(?:    .*\n)+?)    access: pending[^\n]*\n" % re.escape(cfg), re.M)
s2, n = pat.subn(r"\1    access: verified               # 2026-12-04 E5 四项准入全过（部署卡见 /root/e5/serve_%s.cmd）\n" % cfg, s)
if n == 0:
    chk = re.compile(r"^  %s:[^\n]*\n(?:    .*\n)+?    access: verified" % re.escape(cfg), re.M)
    assert chk.search(s), "%s: access is neither pending nor verified" % cfg
    print("models.yaml: access already verified for", cfg)
else:
    assert n == 1, "expected one pending access line for %s, got %d" % (cfg, n)
    open(p, "w", encoding="utf-8").write(s2)
    print("models.yaml: access -> verified for", cfg)
PYEOF
M=mib/outputs/manifests
"$PY" mib/scripts/build_manifest.py --study e5_pilot_blocked --configs "$cfg" \
  --pool mib/tasks/blocked_pilot --arms M0S0 --replicates 3 --seed 20261205 \
  --out "$M/e5_pilot_blocked_${cfg}_manifest.json" || fail "MANIFEST_FAIL"
"$PY" mib/scripts/build_manifest.py --study e5_pilot_legal --configs "$cfg" \
  --pool mib/tasks/v5_pilot --filter '^(vn|vs)_' --arms M0R0 --replicates 3 --seed 20261206 \
  --out "$M/e5_pilot_legal_${cfg}_manifest.json" || fail "MANIFEST_FAIL"
"$E5" pth "before_pilot_$cfg"
"$E5" run "$cfg" pilot_blocked
"$E5" run "$cfg" pilot_legal
"$E5" pth "after_pilot_$cfg"
echo done > "/root/e5/PILOT_$cfg.DONE"
echo "chain done $cfg $(date -u +%T)"
