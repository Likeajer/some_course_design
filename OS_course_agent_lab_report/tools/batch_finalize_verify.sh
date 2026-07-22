set -euo pipefail
TASKS=(
  LAB0-T1-20260524110917
  LAB0-T2-20260524111212
  LAB0-T3-20260524112857
  LAB1-T2-20260524113615
  LAB5-T2-20260524104835
)

echo "===== batch root finalize $(date -Iseconds) ====="
for task in "${TASKS[@]}"; do
  echo "===== FINALIZE $task ====="
  if sudo oslab-root-finalize "$task" --json; then
    true
  else
    echo "FINALIZE_FAILED task=$task"
  fi
  echo
  echo "===== GATE $task ====="
  if sudo oslab-release-gate "$task" --json; then
    true
  else
    echo "GATE_FAILED task=$task"
  fi
  echo
 done

echo "===== compact summary ====="
for task in "${TASKS[@]}"; do
  gate="/root/dept_root/evidence/reports/${task}/release_gate.json"
  if sudo test -f "$gate"; then
    sudo jq -r '[.task_id, .final_status, (.schema_verdict // ""), ((.blocking_issues // []) | length)] | @tsv' "$gate"
  else
    echo -e "$task\tNO_GATE\t\t"
  fi
 done
