#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
exec "${PYTHON:-python}" -m kairos.feature_ablation --data "${KAIROS_DATA:-data}" --out "${KAIROS_OUT:-runs}/allocation"
