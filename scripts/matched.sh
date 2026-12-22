#!/usr/bin/env bash
# A single allocation for the controlled study. Four disjoint rank pairs evaluate
# the four cells. The two current-prompt pairs also replay the location panel.
set -euo pipefail
cd "$(dirname "$0")/.."
kind=$1
[[ "$kind" == eval || "$kind" == sft ]]
version=${KAIROS_RUN:-001}
[[ "$version" =~ ^[0-9]{3}$ ]]
root=${KAIROS_OUT:-runs}
py=${PYTHON:-python}
name=train-kairos-$kind-4b-format-v1-$version
if [[ "${KAIROS_DRY_RUN:-0}" == 1 ]]; then
   echo "$name  8 processes  bash ./scripts/matched.sh $kind"
   exit 0
fi
if [[ -n "${KAIROS_SUBMIT:-}" ]]; then
   exec "$KAIROS_SUBMIT" "$name" 8 bash ./scripts/matched.sh "$kind"
fi
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MICRO=4
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
devices=$("$py" -c 'import torch,os; assert torch.cuda.device_count()==8; print(os.getenv("CUDA_VISIBLE_DEVICES") or "0,1,2,3,4,5,6,7")')
IFS=, read -ra ids <<<"$devices"
[[ ${#ids[@]} == 8 ]]
if [[ "$kind" == sft ]]; then
   [[ -z "${RESUME:-}" ]]
   export KAIROS_DATA=${KAIROS_FORMAT_DATA:?Specify normalized data}
   test -f "$KAIROS_DATA/changes.json"
   exec "$py" -m torch.distributed.run --standalone --nproc-per-node 8 -m kairos.vlm.train 4b control sft "$root/$name"
fi
mkdir -p "$root"
mkdir "$root/$name"
pair() {
    local start=$1 arm=$2 layout=$3
    export CUDA_VISIBLE_DEVICES="${ids[$start]},${ids[$((start+1))]}" KAIROS_LAYOUT="$layout"
    local checkpoint="$root/train-kairos-sft-4b-$arm-v1-$version"
    local -a generate=("$py" -m torch.distributed.run --standalone --nproc-per-node 2 -m kairos.vlm.evaluate 4b control)
    "${generate[@]}" external "$root/$name/$arm-$layout" "$checkpoint"
    "$py" -m kairos.vlm.score "$root/$name/$arm-$layout"
    if [[ "$layout" == current && -f "${KAIROS_DATA:-data}/evaluation.jsonl" ]]; then
        "${generate[@]}" eval "$root/$name/internal-$arm" "$checkpoint"
        "$py" -m kairos.vlm.score "$root/$name/internal-$arm"
    fi
}
pair 0 control current & a=$!
pair 2 format current & b=$!
pair 4 control original & c=$!
pair 6 format original & d=$!
failed=0
for pid in "$a" "$b" "$c" "$d"; do wait "$pid" || failed=1; done
[[ "$failed" == 0 ]]
"$py" -m kairos.vlm.matched "$root/$name"
if [[ -d "$root/$name/internal-control" ]]; then
    "$py" -m kairos.vlm.score "$root/$name/internal-format" --reference "$root/$name/internal-control"
fi
