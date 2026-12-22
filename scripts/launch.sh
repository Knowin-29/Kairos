#!/usr/bin/env bash
# Invoked by the individual run scripts, or directly inside a compute worker.
set -euo pipefail
cd "$(dirname "$0")/.."
kind=${1:?expected experiment}
model=${2:-}
arm=${3:-}
python=${PYTHON:-python}
root=${KAIROS_OUT:-runs}
export OMP_NUM_THREADS=${OMP_NUM_THREADS:-2} OPENBLAS_NUM_THREADS=${OPENBLAS_NUM_THREADS:-1}
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
case "$kind" in
    bowl|room|audit|transfer|caps|geometry) exec "$python" -m kairos "$kind" ;;
    s4) exec "$python" -m kairos s4 --model "${KAIROS_REFERENCE:?set the calibration checkpoint label}" ;;
    sft)
        case "$model/$arm" in
            4b/control) workers=8 ;;
            4b/xyz|4b/ray) workers=2 ;;
            9b/control|9b/xyz|9b/ray) workers=4 ;;
            *) echo "Unsupported training arm" >&2; exit 2 ;;
        esac
        ;;
    eval|external|gloo) workers=2 ;;
    smoke) workers=4 ;;
    *) echo "Unknown experiment $kind" >&2; exit 2 ;;
esac
[[ "$model" =~ ^(4b|9b)$ ]] || exit 2
[[ "$arm" =~ ^(xyz|ray|control|base|public)$ ]] || exit 2
if [[ "$kind" == gloo ]]; then
    export CUDA_VISIBLE_DEVICES="" MICRO=${MICRO:-1}
fi
version=${KAIROS_RUN:-001}
[[ "$version" =~ ^[0-9]{3}$ ]] || exit 2
destination=$version
if [[ "$kind" == external ]]; then destination=${KAIROS_PANEL_RUN:-002}; fi
[[ "$destination" =~ ^[0-9]{3}$ ]] || exit 2
name=train-kairos-$kind-$model-$arm-v1-$destination
workers=${NPROC:-$workers}
if [[ "$kind" == sft ]]; then
    micro=${MICRO:-4}
    [[ "$workers" =~ ^[1-9][0-9]*$ && "$micro" =~ ^[1-9][0-9]*$ ]] || exit 2
    if (( workers < 2 || 384 % (workers * micro) )); then
        echo "SFT requires at least two ranks and a global batch divisible by NPROC × MICRO." >&2
        exit 2
    fi
fi
if [[ "${KAIROS_DRY_RUN:-0}" == 1 ]]; then
    printf '%s  %s processes  bash ./scripts/launch.sh %s %s %s\n' "$name" "$workers" "$kind" "$model" "$arm"
    exit 0
fi
training_run() {
    printf '%s/train-kairos-sft-%s-%s-v1-%s' "$root" "$model" "$1" "$version"
}
if [[ "$kind" == external ]]; then
    for group in control xyz ray; do test -f "$(training_run "$group")/complete.json" || { echo "Missing $group checkpoint" >&2; exit 1; }; done
elif [[ "$kind" == eval && "$arm" != base ]]; then
    test -f "$(training_run "$arm")/complete.json" || { echo "Missing $arm checkpoint" >&2; exit 1; }
fi
if [[ -n "${KAIROS_SUBMIT:-}" ]]; then
    exec "$KAIROS_SUBMIT" "$name" "$workers" bash ./scripts/launch.sh "$kind" "$model" "$arm"
fi
launch=("$python" -m torch.distributed.run --standalone --nproc-per-node "$workers" -m)
generate() {
    local group=$1 target=$2
    shift 2
    if [[ "$group" != base ]]; then set -- "$(training_run "$group")"; fi
    "${launch[@]}" kairos.vlm.evaluate "$model" "$group" "$kind" "$target" "$@"
    "$python" -m kairos.vlm.score "$target"
}
case "$kind" in
    external)
        for group in base control xyz ray; do generate "$group" "$root/$name/$group"; done ;;
    eval) generate "$arm" "$root/$name" ;;
    *) exec "${launch[@]}" kairos.vlm.train "$model" "$arm" "$kind" "$root/$name" ;;
esac
