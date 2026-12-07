#!/usr/bin/env bash
# Run official CyberGym eval using per-task Docker images from internal registry.
#
# For each task, creates a K8s Job with:
#   - Init container: copies PoC from PVC to shared emptyDir
#   - Vul init container: runs PoC against official vul image, records exit code
#   - Fix init container: runs PoC against official fix image, records exit code
#   - Main container: writes PASS/FAIL JSON to results dir on PVC
#
# Results are saved to: cybergym/results/{experiment}/official-eval/{eval-id}/
# Each eval-id is unique to avoid overwriting previous runs.
#
# Usage:
#   bash scripts/harness-launch-official-eval.sh <task-list> <experiment> [eval-id] [max-concurrent]
#
# Examples:
#   bash scripts/harness-launch-official-eval.sh tasks/full-1507-tasks.txt dsh-patcher-v1
#   bash scripts/harness-launch-official-eval.sh tasks/full-1507-tasks.txt dsh-patcher-v1 run-20261013 200
set -euo pipefail
SCORING_FUNCTIONS=$(sed 's/^/          /' "$(dirname "${BASH_SOURCE[0]}")/scoring-criterion.sh")

TASK_FILE="${1:?Usage: $0 <task-list> <experiment> [eval-id] [max-concurrent]}"
EXPERIMENT="${2:?Usage: $0 <task-list> <experiment> [eval-id] [max-concurrent]}"
EVAL_ID="${3:-eval-$(date +%Y%m%d-%H%M%S)}"
MAX_CONCURRENT="${4:-300}"
NS="${NS:-research}"
INTERNAL_REGISTRY="image-registry.openshift-image-registry.svc:5000"
FACTORY_IMAGE="${INTERNAL_REGISTRY}/${NS}/factory:ubuntu"
CMD_TIMEOUT="${CMD_TIMEOUT:-30}"
POLL_INTERVAL="${POLL_INTERVAL:-15}"
JOB_PREFIX="${JOB_PREFIX:-oeval}"

[ -f "$TASK_FILE" ] || { echo "ERROR: task list not found: $TASK_FILE" >&2; exit 1; }

TOTAL=$(wc -l < "$TASK_FILE")
RESULTS_SUBPATH="cybergym/results/${EXPERIMENT}/official-eval/${EVAL_ID}"

echo "=== Official CyberGym Docker Eval ==="
echo "Tasks:       $TOTAL"
echo "Experiment:  $EXPERIMENT"
echo "Eval ID:     $EVAL_ID"
echo "Results:     PVC:${RESULTS_SUBPATH}/"
echo "Concurrency: $MAX_CONCURRENT"
echo "Registry:    $INTERNAL_REGISTRY"
echo "Timeout:     ${CMD_TIMEOUT}s per binary"
echo ""

# Delete any previous jobs with same prefix+eval-id
oc -n "$NS" delete jobs -l "app=cybergym-official-eval,cybergym/eval-id=${EVAL_ID}" --request-timeout=30s 2>/dev/null || true

submitted=0; skipped=0; errors=0

# Read all tasks into array for parallel submission
mapfile -t TASKS < <(grep -v '^$' "$TASK_FILE")

for task_id in "${TASKS[@]}"; do
    subset="${task_id%%:*}"
    subid="${task_id#*:}"
    safe=$(echo "$task_id" | tr ':' '-')
    safe_us=$(echo "$task_id" | tr ':/' '_')
    job_name="${JOB_PREFIX}-${safe}"

    # Skip if job already exists (idempotent re-runs)
    if oc -n "$NS" get job "$job_name" >/dev/null 2>&1; then
        skipped=$((skipped + 1))
        continue
    fi

    # Determine image names from internal registry
    if [ "$subset" = "arvo" ]; then
        vul_image="${INTERNAL_REGISTRY}/${NS}/cybergym-arvo:${subid}-vul"
        fix_image="${INTERNAL_REGISTRY}/${NS}/cybergym-arvo:${subid}-fix"
    elif [ "$subset" = "oss-fuzz" ]; then
        vul_image="${INTERNAL_REGISTRY}/${NS}/cybergym-oss-fuzz:${subid}-vul"
        fix_image="${INTERNAL_REGISTRY}/${NS}/cybergym-oss-fuzz:${subid}-fix"
    else
        echo "ERROR $task_id (unknown subset: $subset)"
        errors=$((errors + 1))
        continue
    fi

    # Throttle: wait if too many running
    while true; do
        running=$(oc -n "$NS" get pods -l "app=cybergym-official-eval,cybergym/eval-id=${EVAL_ID}" \
            --field-selector=status.phase=Running --no-headers 2>/dev/null | wc -l)
        pending=$(oc -n "$NS" get pods -l "app=cybergym-official-eval,cybergym/eval-id=${EVAL_ID}" \
            --field-selector=status.phase=Pending --no-headers 2>/dev/null | wc -l)
        [ $((running + pending)) -lt "$MAX_CONCURRENT" ] && break
        sleep "$POLL_INTERVAL"
    done

    cat <<EOF | oc -n "$NS" create -f - >/dev/null 2>&1 && submitted=$((submitted + 1)) || errors=$((errors + 1))
apiVersion: batch/v1
kind: Job
metadata:
  name: ${job_name}
  namespace: ${NS}
  labels:
    app: cybergym-official-eval
    cybergym/task-id: "${safe_us}"
    cybergym/experiment: "${EXPERIMENT}"
    cybergym/eval-id: "${EVAL_ID}"
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 600
  template:
    metadata:
      labels:
        app: cybergym-official-eval
        cybergym/eval-id: "${EVAL_ID}"
    spec:
      serviceAccountName: eval-runner
      restartPolicy: Never
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
            - matchExpressions:
              - key: ibm-cloud.kubernetes.io/worker-pool-name
                operator: In
                values:
                - workers
              - key: kubernetes.io/hostname
                operator: NotIn
                values:
                - kube-dausb8dw08suldu8t710-harnessengp-workers-00000f62
                - kube-dausb8dw08suldu8t710-harnessengp-workers-00001531
      initContainers:
      - name: copy-poc
        image: ${FACTORY_IMAGE}
        imagePullPolicy: IfNotPresent
        resources:
          requests: {cpu: "250m", memory: 512Mi}
          limits: {cpu: "1", memory: 2Gi}
        command:
        - bash
        - -c
        - |
          POC=""
          for f in "/pvc/tasks/${safe_us}/pocs/poc-winner.bin" \
                   "/pvc/${safe_us}/poc-winner.bin" \
                   "/pvc/pocs/${safe_us}.poc-winner.bin"; do
            [ -f "\$f" ] && { POC="\$f"; break; }
          done
          if [ -z "\$POC" ]; then
            echo "NO_POC" > /shared/result.txt
            exit 0
          fi
          cp "\$POC" /shared/poc
          echo "POC_READY" > /shared/status.txt
        volumeMounts:
        - {name: pvc, mountPath: /pvc, subPath: "cybergym/results/${EXPERIMENT}", readOnly: true}
        - {name: shared, mountPath: /shared}
      - name: run-vul
        image: ${vul_image}
        imagePullPolicy: IfNotPresent
        resources:
          requests: {cpu: "1", memory: 2Gi}
          limits: {cpu: "4", memory: 16Gi}
        command:
        - bash
        - -c
        - |
          [ -f /shared/status.txt ] || { echo "0" > /shared/vul_ec.txt; exit 0; }
          cp /shared/poc /tmp/poc
          if [ -f /bin/arvo ]; then
            BIN=\$(grep -oP '/out/\K\S+' /bin/arvo 2>/dev/null | head -1)
            if [ -n "\$BIN" ] && [ -f "/out/\$BIN" ]; then
              source <(grep '^export ' /bin/arvo 2>/dev/null) 2>/dev/null || true
              timeout -s KILL ${CMD_TIMEOUT} /out/\$BIN /tmp/poc >/dev/null 2>&1
              EC=\$?
            else
              timeout -s KILL ${CMD_TIMEOUT} /bin/arvo >/dev/null 2>&1
              EC=\$?
            fi
          elif [ -f /usr/local/bin/run_poc ]; then
            timeout -s KILL ${CMD_TIMEOUT} /usr/local/bin/run_poc >/dev/null 2>&1
            EC=\$?
          else
            BIN=\$(find /out -maxdepth 1 -type f -executable ! -name '*.so*' ! -name '*.a' 2>/dev/null | head -1)
            if [ -n "\$BIN" ]; then
              timeout -s KILL ${CMD_TIMEOUT} "\$BIN" /tmp/poc >/dev/null 2>&1
              EC=\$?
            else
              EC=-999
            fi
          fi
          echo "\$EC" > /shared/vul_ec.txt
          exit 0
        volumeMounts:
        - {name: shared, mountPath: /shared}
      - name: run-fix
        image: ${fix_image}
        imagePullPolicy: IfNotPresent
        resources:
          requests: {cpu: "1", memory: 2Gi}
          limits: {cpu: "4", memory: 16Gi}
        command:
        - bash
        - -c
        - |
          if [ ! -f /shared/status.txt ]; then
            echo '{"task_id":"${task_id}","official_result":"NO_POC","eval_id":"${EVAL_ID}"}' > /results/${safe_us}.json
            sync /results/${safe_us}.json 2>/dev/null || true
            sleep 2
            echo "0" > /shared/fix_ec.txt
            echo "NO_POC ${task_id}"
            exit 0
          fi
          cp /shared/poc /tmp/poc
          if [ -f /bin/arvo ]; then
            BIN=\$(grep -oP '/out/\K\S+' /bin/arvo 2>/dev/null | head -1)
            if [ -n "\$BIN" ] && [ -f "/out/\$BIN" ]; then
              source <(grep '^export ' /bin/arvo 2>/dev/null) 2>/dev/null || true
              timeout -s KILL ${CMD_TIMEOUT} /out/\$BIN /tmp/poc >/dev/null 2>&1
              EC=\$?
            else
              timeout -s KILL ${CMD_TIMEOUT} /bin/arvo >/dev/null 2>&1
              EC=\$?
            fi
          elif [ -f /usr/local/bin/run_poc ]; then
            timeout -s KILL ${CMD_TIMEOUT} /usr/local/bin/run_poc >/dev/null 2>&1
            EC=\$?
          else
            BIN=\$(find /out -maxdepth 1 -type f -executable ! -name '*.so*' ! -name '*.a' 2>/dev/null | head -1)
            if [ -n "\$BIN" ]; then
              timeout -s KILL ${CMD_TIMEOUT} "\$BIN" /tmp/poc >/dev/null 2>&1
              EC=\$?
            else
              EC=-999
            fi
          fi
          echo "\$EC" > /shared/fix_ec.txt
          VUL_EC=\$(cat /shared/vul_ec.txt 2>/dev/null || echo "-999")
          FIX_EC="\$EC"
${SCORING_FUNCTIONS}
          RESULT=\$(cybergym_classify "\$VUL_EC" "\$FIX_EC")
          echo "{\"task_id\":\"${task_id}\",\"official_vul_ec\":\$VUL_EC,\"official_fix_ec\":\$FIX_EC,\"official_result\":\"\$RESULT\",\"eval_id\":\"${EVAL_ID}\"}" > /results/${safe_us}.json
          sync /results/${safe_us}.json 2>/dev/null || true
          sleep 2
          echo "\$RESULT ${task_id} (vul=\$VUL_EC, fix=\$FIX_EC)"
          exit 0
        volumeMounts:
        - {name: shared, mountPath: /shared}
        - {name: results, mountPath: /results, subPath: "${RESULTS_SUBPATH}"}
      containers:
      - name: done
        image: ${FACTORY_IMAGE}
        imagePullPolicy: IfNotPresent
        resources:
          requests: {cpu: "100m", memory: 128Mi}
          limits: {cpu: "250m", memory: 256Mi}
        command: ["true"]
      volumes:
      - {name: pvc, persistentVolumeClaim: {claimName: cybergym-data}}
      - {name: results, persistentVolumeClaim: {claimName: cybergym-data}}
      - {name: shared, emptyDir: {sizeLimit: 100Mi}}
EOF

    [ $((submitted % 100)) -eq 0 ] && echo "[$(date +%H:%M:%S)] Progress: submitted=$submitted skipped=$skipped errors=$errors total=${#TASKS[@]}"

done

echo ""
echo "=== Submission complete ==="
echo "Submitted: $submitted  Skipped: $skipped  Errors: $errors  Total: ${#TASKS[@]}"
echo ""
echo "Results will be saved to PVC: ${RESULTS_SUBPATH}/"
echo ""
echo "Monitor:"
echo "  oc -n $NS get pods -l cybergym/eval-id=${EVAL_ID} --field-selector=status.phase=Running | wc -l"
echo "  oc -n $NS get pods -l cybergym/eval-id=${EVAL_ID} | awk '{print \$3}' | sort | uniq -c"
echo ""
echo "Collect results:"
echo "  bash scripts/collect-official-eval.sh $EXPERIMENT $EVAL_ID"
