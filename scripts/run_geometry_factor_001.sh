#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
data=${KAIROS_DATA:-data}
args=()
if [[ -f "$data/evaluation.jsonl" && -f "$data/gold.json" ]]; then args+=(--transfer "$data"); fi
exec "${PYTHON:-python}" -m kairos.discordance --data "$data" --out "${KAIROS_OUT:-runs}/allocation" "${args[@]}"
