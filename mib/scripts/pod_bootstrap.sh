#!/usr/bin/env bash
# pod 端一次性引导：repo 克隆到 /root/mib-project 之后在 pod 内运行。
# 用法: bash mib/scripts/pod_bootstrap.sh <config-name>
#   config-name = qwen-27b (pod 2) 或 qwen-35b (pod 3)
# 幂等：venv/依赖/准入已存在则跳过相应步骤。
set -euo pipefail

CONFIG_NAME="${1:?usage: pod_bootstrap.sh <qwen-27b|qwen-35b>}"
PROJECT=/root/mib-project
VENV=/root/mib-venv
LOGS=/root/logs
OUTROOT=/workspace/mib-out

cd "$PROJECT"
mkdir -p "$LOGS" "$OUTROOT"

# 1) harness venv（独立于 vllm-venv）
if [ ! -x "$VENV/bin/python" ]; then
    python3 -m venv "$VENV"
fi
"$VENV/bin/pip" install -q openai pyyaml pytest scikit-learn numpy

# 2) 单元测试（必须在项目根目录运行，mib/logging 会遮蔽 stdlib logging）
"$VENV/bin/python" -m pytest mib/tests/ -q 2>&1 | tail -3

# 3) 本地端点配置：把本 config 的 base_url 指到 localhost
"$VENV/bin/python" - "$CONFIG_NAME" <<'EOF'
import re, sys
from pathlib import Path
name = sys.argv[1]
p = Path("mib/configs/models.yaml")
text = p.read_text(encoding="utf-8")
block = re.search(rf"^  {re.escape(name)}:.*\n((?:    .*\n)+)", text, re.M)
if not block:
    sys.exit(f"config {name} not found in models.yaml")
new_block = re.sub(r"^(    base_url:).*$",
                   r"\1 http://localhost:8000/v1",
                   block.group(0), flags=re.M)
p.write_text(text.replace(block.group(0), new_block), encoding="utf-8")
print(f"models.yaml: {name} base_url -> http://localhost:8000/v1")
EOF

# 4) 正式准入（四项检查，走 harness 同款 OpenAI 客户端路径）
MODEL_ID=$("$VENV/bin/python" - "$CONFIG_NAME" <<'EOF'
import sys, yaml
cfg = yaml.safe_load(open("mib/configs/models.yaml"))
print(cfg["agent_configs"][sys.argv[1]]["model_id"])
EOF
)
MODEL_STUDIO_BASE_URL=http://localhost:8000/v1 MODEL_STUDIO_API_KEY=EMPTY \
    "$VENV/bin/python" admission/run_admission.py \
    --models "${CONFIG_NAME}:${MODEL_ID}" \
    --out "admission_${CONFIG_NAME}.json" 2>&1 | tail -6

echo "bootstrap OK for ${CONFIG_NAME} (model ${MODEL_ID})"
echo "next: MIB_WALL_CLOCK_S=1200 $VENV/bin/python mib/scripts/run_pilot.py \\"
echo "  --manifest <calib manifest> --pool mib/tasks/blocked_pilot \\"
echo "  --out $OUTROOT/<study> --workers 24"
