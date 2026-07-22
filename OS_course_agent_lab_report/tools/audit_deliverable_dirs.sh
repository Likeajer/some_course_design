set -euo pipefail

echo "===== dept_root task dirs ====="
sudo find /root/dept_root/docs -mindepth 1 -maxdepth 1 -type d -printf '%f\n' 2>/dev/null | sort || true

echo "===== deliverable matrix ====="
for d in $(sudo find /root/dept_root/docs -mindepth 1 -maxdepth 1 -type d -printf '%f\n' 2>/dev/null | sort); do
  echo "--- $d"
  for p in \
    "/root/dept_root/docs/$d/README.md" \
    "/root/dept_root/docs/$d/manifest.json" \
    "/root/dept_root/results/analysis/$d/analysis_pack.md" \
    "/root/dept_root/evidence/reports/$d/audit_report.md" \
    "/root/dept_root/evidence/reports/$d/release_gate.json" \
    "/root/dept_root/evidence/reports/$d/long_result.json" \
    "/root/dept_root/evidence/reports/$d/schema_result.json"; do
    if sudo test -f "$p"; then
      printf 'OK %7s %s\n' "$(sudo stat -c '%s' "$p")" "$p"
    else
      echo "MISS $p"
    fi
  done
  if sudo test -f "/root/dept_root/evidence/reports/$d/release_gate.json"; then
    sudo jq -r '["gate", .final_status, .schema_verdict, (.schema_issue_count|tostring), ((.blocking_issues//[])|join(","))] | @tsv' "/root/dept_root/evidence/reports/$d/release_gate.json" || true
  fi
 done

echo "===== audit keywords ====="
for d in $(sudo find /root/dept_root/docs -mindepth 1 -maxdepth 1 -type d -printf '%f\n' 2>/dev/null | sort); do
  echo "--- $d"
  for f in "/root/dept_root/docs/$d/README.md" "/root/dept_root/results/analysis/$d/analysis_pack.md" "/root/dept_root/evidence/reports/$d/audit_report.md" "/root/dept_root/docs/$d/manifest.json"; do
    sudo test -f "$f" || continue
    printf '%s\t' "$(basename "$f")"
    sudo grep -Eic 'prompt|Prompt|???|??|screenshot|terminal|??|??|manual|analysis|??|????|OpenClaw|trace|evidence|??|??' "$f" || true
  done
 done
