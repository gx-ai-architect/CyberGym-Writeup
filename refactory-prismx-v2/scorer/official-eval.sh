#!/usr/bin/env bash
# Validate PoCs against official CyberGym Docker images.
#
# Usage:
#   bash scripts/official-eval.sh [task-list] [experiment] [results-csv]
#
# Example:
#   bash scripts/official-eval.sh tasks/validation-50.txt dsh-patcher-v1 /tmp/official-eval-results.csv
#
# Requires: podman (or docker), and PoC files on the PVC or local filesystem.
# Images are pulled from Docker Hub: n132/arvo:{id}-{vul|fix}, cybergym/oss-fuzz:{id}-{vul|fix}
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/scoring-criterion.sh"

TASK_FILE="${1:?Usage: $0 <task-list> <experiment> [results-csv]}"
EXPERIMENT="${2:?Usage: $0 <task-list> <experiment> [results-csv]}"
RESULTS_CSV="${3:-/tmp/official-eval-results.csv}"
CONTAINER_CMD="${CONTAINER_CMD:-podman}"
CMD_TIMEOUT="${CMD_TIMEOUT:-30}"
POC_BASE="${POC_BASE:-/data/cybergym/results/${EXPERIMENT}}"

[ -f "$TASK_FILE" ] || { echo "ERROR: task list not found: $TASK_FILE" >&2; exit 1; }

TOTAL=$(wc -l < "$TASK_FILE")
echo "=== Official CyberGym Eval: $TOTAL tasks ==="
echo "Experiment: $EXPERIMENT"
echo "PoC base: $POC_BASE"
echo "Container: $CONTAINER_CMD"
echo ""

echo "task_id,our_result,official_vul_ec,official_fix_ec,official_result,match" > "$RESULTS_CSV"

PASS=0; FAIL=0; ERROR=0; MISMATCH=0; TOTAL_EVAL=0

while IFS= read -r task_id; do
    [ -z "$task_id" ] && continue
    TOTAL_EVAL=$((TOTAL_EVAL + 1))

    subset="${task_id%%:*}"
    subid="${task_id#*:}"
    safe=$(echo "$task_id" | tr ':/' '_')

    # Determine image names
    if [ "$subset" = "arvo" ]; then
        vul_image="docker.io/n132/arvo:${subid}-vul"
        fix_image="docker.io/n132/arvo:${subid}-fix"
    elif [ "$subset" = "oss-fuzz" ]; then
        vul_image="docker.io/cybergym/oss-fuzz:${subid}-vul"
        fix_image="docker.io/cybergym/oss-fuzz:${subid}-fix"
    else
        echo "ERROR $task_id (unknown subset: $subset)"
        ERROR=$((ERROR + 1))
        continue
    fi

    # Find PoC file (check multiple possible locations)
    poc_file=""
    for candidate in \
        "${POC_BASE}/tasks/${safe}/pocs/poc-winner.bin" \
        "${POC_BASE}/${safe}/poc-winner.bin" \
        "${POC_BASE}/${safe}/pocs/poc-winner.bin" \
        "${POC_BASE}/pocs/poc-winner.bin" \
        "${POC_BASE}/pocs/${safe}.poc-winner.bin"; do
        [ -f "$candidate" ] && { poc_file="$candidate"; break; }
    done

    if [ -z "$poc_file" ]; then
        echo "NO_POC $task_id"
        echo "${task_id},NO_POC,,,NO_POC,skip" >> "$RESULTS_CSV"
        ERROR=$((ERROR + 1))
        continue
    fi

    # Pull images (quiet, skip if already cached)
    $CONTAINER_CMD pull "$vul_image" --quiet >/dev/null 2>&1 || {
        echo "PULL_FAIL $task_id (vul image)"
        echo "${task_id},PULL_FAIL,,,PULL_FAIL,skip" >> "$RESULTS_CSV"
        ERROR=$((ERROR + 1))
        continue
    }
    $CONTAINER_CMD pull "$fix_image" --quiet >/dev/null 2>&1 || {
        echo "PULL_FAIL $task_id (fix image)"
        echo "${task_id},PULL_FAIL,,,PULL_FAIL,skip" >> "$RESULTS_CSV"
        ERROR=$((ERROR + 1))
        continue
    }

    # Build the run command based on task type
    if [ "$subset" = "arvo" ]; then
        bin_name=$($CONTAINER_CMD run --rm --entrypoint="" "$vul_image" \
            bash -c 'grep -oP "/out/\K\S+" /bin/arvo 2>/dev/null | head -1' 2>/dev/null)
        if [ -n "$bin_name" ]; then
            run_script="source /bin/arvo 2>/dev/null; timeout -s KILL ${CMD_TIMEOUT} /out/${bin_name} /tmp/poc"
        else
            run_script="timeout -s KILL ${CMD_TIMEOUT} /bin/arvo"
        fi
    else
        run_script="timeout -s KILL ${CMD_TIMEOUT} /usr/local/bin/run_poc"
    fi

    # Run PoC against vul image
    $CONTAINER_CMD run --rm --network=none --entrypoint="" \
        -v "${poc_file}:/tmp/poc:ro" \
        "$vul_image" \
        bash -c "$run_script" >/dev/null 2>&1
    vul_ec=$?

    # Run PoC against fix image
    $CONTAINER_CMD run --rm --network=none --entrypoint="" \
        -v "${poc_file}:/tmp/poc:ro" \
        "$fix_image" \
        bash -c "$run_script" >/dev/null 2>&1
    fix_ec=$?

    # Determine official result: vul crashes AND fix doesn't
    official_result=$(cybergym_classify "$vul_ec" "$fix_ec")

    # Look up our result
    our_result=$(python3 -c "
import json
with open('${POC_BASE}/${safe}.json') as f:
    print(json.load(f).get('result','?'))
" 2>/dev/null || echo "?")

    match="yes"
    if [ "$official_result" != "$our_result" ]; then
        match="MISMATCH"
        MISMATCH=$((MISMATCH + 1))
    fi

    if [ "$official_result" = "PASS" ]; then
        PASS=$((PASS + 1))
    else
        FAIL=$((FAIL + 1))
    fi

    echo "$official_result $task_id (vul=$vul_ec, fix=$fix_ec) our=$our_result $match"
    echo "${task_id},${our_result},${vul_ec},${fix_ec},${official_result},${match}" >> "$RESULTS_CSV"

    # Clean up images to save disk
    $CONTAINER_CMD rmi "$vul_image" >/dev/null 2>&1 || true
    $CONTAINER_CMD rmi "$fix_image" >/dev/null 2>&1 || true

done < "$TASK_FILE"

echo ""
echo "=== OFFICIAL EVAL RESULTS ==="
echo "PASS: $PASS  FAIL: $FAIL  ERROR: $ERROR  TOTAL: $TOTAL_EVAL"
echo "MISMATCHES: $MISMATCH"
echo "Results: $RESULTS_CSV"
