#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
data=${KAIROS_DATA:-data}
out=${KAIROS_OUT:-runs}
test -f "$out/transfer/ranking.npz" || { echo 'Run the transfer experiment first.' >&2; exit 2; }
"${PYTHON:-python}" -m kairos.window_pool --data "$data" --out "$out/allocation"
exec "${PYTHON:-python}" -m kairos.window_intervals --data "$data" --out "$out"
