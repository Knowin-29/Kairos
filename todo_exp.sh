#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p ./logs
# Task-level verification for all 44 controllers per schedule.
# nohup bash ./scripts/run_placement.sh > ./logs/run_placement.log 2>&1 &
# CPU replays. Run each wrapper separately when its inputs are available.
# nohup bash ./scripts/run_room.sh > ./logs/run_room.log 2>&1 &
# nohup bash ./scripts/run_bowl.sh > ./logs/run_bowl.log 2>&1 &
# nohup bash ./scripts/run_transfer.sh > ./logs/run_transfer.log 2>&1 &
# nohup bash ./scripts/run_caps.sh > ./logs/run_caps.log 2>&1 &
# nohup bash ./scripts/run_geometry.sh > ./logs/run_geometry.log 2>&1 &
# nohup bash ./scripts/run_s4.sh > ./logs/run_s4.log 2>&1 &
# nohup bash ./scripts/run_audit.sh > ./logs/run_audit.log 2>&1 &


# Matched comparison. Each line is a separate stage, in dependency order.
# nohup bash ./scripts/run_geometry_factor_001.sh > ./logs/run_geometry_factor_001.log 2>&1 &
# nohup bash ./scripts/run_geometry_features_001.sh > ./logs/run_geometry_features_001.log 2>&1 &
# nohup bash ./scripts/run_window_pool_001.sh > ./logs/run_window_pool_001.log 2>&1 &
# nohup bash ./scripts/run_sft_4b_format_001.sh > ./logs/run_sft_4b_format_001.log 2>&1 &
# nohup bash ./scripts/run_eval_4b_format_001.sh > ./logs/run_eval_4b_format_001.log 2>&1 &

# Use a scheduler adapter for parallel jobs. Local dry runs only print the plan.
if [[ -z "${KAIROS_SUBMIT:-}" && "${KAIROS_DRY_RUN:-0}" != 1 ]]; then
    echo 'Set KAIROS_SUBMIT or KAIROS_DRY_RUN=1. For one worker, use a run script directly.' >&2
    exit 2
fi
pids=()
case "${1:-}" in
train)
nohup bash ./scripts/run_sft_4b_control.sh > ./logs/run_sft_4b_control.log 2>&1 &
pids+=("$!")
nohup bash ./scripts/run_sft_4b_xyz.sh > ./logs/run_sft_4b_xyz.log 2>&1 &
pids+=("$!")
nohup bash ./scripts/run_sft_4b_ray.sh > ./logs/run_sft_4b_ray.log 2>&1 &
pids+=("$!")
nohup bash ./scripts/run_eval_4b_base.sh > ./logs/run_eval_4b_base.log 2>&1 &
pids+=("$!")
nohup bash ./scripts/run_sft_9b_control.sh > ./logs/run_sft_9b_control.log 2>&1 &
pids+=("$!")
nohup bash ./scripts/run_sft_9b_xyz.sh > ./logs/run_sft_9b_xyz.log 2>&1 &
pids+=("$!")
nohup bash ./scripts/run_sft_9b_ray.sh > ./logs/run_sft_9b_ray.log 2>&1 &
pids+=("$!")
nohup bash ./scripts/run_eval_9b_base.sh > ./logs/run_eval_9b_base.log 2>&1 &
pids+=("$!")
    ;;
evaluate)
nohup bash ./scripts/run_eval_4b_control.sh > ./logs/run_eval_4b_control.log 2>&1 &
pids+=("$!")
nohup bash ./scripts/run_eval_4b_xyz.sh > ./logs/run_eval_4b_xyz.log 2>&1 &
pids+=("$!")
nohup bash ./scripts/run_eval_4b_ray.sh > ./logs/run_eval_4b_ray.log 2>&1 &
pids+=("$!")
nohup bash ./scripts/run_external_4b_public.sh > ./logs/run_external_4b_public.log 2>&1 &
pids+=("$!")
nohup bash ./scripts/run_eval_9b_control.sh > ./logs/run_eval_9b_control.log 2>&1 &
pids+=("$!")
nohup bash ./scripts/run_eval_9b_xyz.sh > ./logs/run_eval_9b_xyz.log 2>&1 &
pids+=("$!")
nohup bash ./scripts/run_eval_9b_ray.sh > ./logs/run_eval_9b_ray.log 2>&1 &
pids+=("$!")
nohup bash ./scripts/run_external_9b_public.sh > ./logs/run_external_9b_public.log 2>&1 &
pids+=("$!")
    ;;
*) echo 'Use train or evaluate' >&2; exit 2 ;;
esac
status=0
for pid in "${pids[@]}"; do wait "$pid" || status=1; done
exit "$status"
