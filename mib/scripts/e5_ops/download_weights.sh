#!/usr/bin/env bash
# E5 后续候选权重下载（固定快照 sha；排除重复的 consolidated / original 副本）
export HF_HOME=/workspace/hf
dl() {
  echo "START $1 $(date -u +%T)"
  # shellcheck disable=SC2086
  if hf download "$1" --revision "$2" $3 >> /root/e5/dl2_detail.log 2>&1; then
    echo "OK $1 $(date -u +%T)"
  else
    echo "FAIL $1 $(date -u +%T)"
  fi
}
dl mistralai/Devstral-Small-2-24B-Instruct-2512 d9ff3a2e073c5593f4d4fef4513eb067e862839f "--exclude consolidated*"
dl allenai/Olmo-3.1-32B-Instruct ac0587e4a7744a551c059d8cd17ba220bc940dae ""
dl openai/gpt-oss-20b 6cee5e81ee83917806bbde320786a8fb61efebee "--exclude original/* --exclude metal/*"
dl google/gemma-4-12B-it 43c9d014b231474fa7212dbb48a762566c2b255d ""
echo "ALLDONE $(date -u +%T)"
