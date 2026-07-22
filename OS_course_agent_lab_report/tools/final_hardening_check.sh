#!/usr/bin/env bash
set -u
echo '===== service ====='
systemctl is-active long-bridge-worker.service || true
echo '===== tools ====='
ls -lah /usr/local/bin/oslab-bridge-schema /usr/local/bin/oslab-bridge-manifest /usr/local/bin/long-bridge-worker.sh
echo '===== validation perms ====='
ls -ld /srv/oslab/bridge/validation
echo '===== worker markers ====='
grep -n 'VALIDATION_DIR\|mark_duplicate_result\|write_validation_failed_result\|result.final.validation\|downgraded to FAIL' /usr/local/bin/long-bridge-worker.sh
echo '===== LAB5 schema check ====='
oslab-bridge-schema /srv/oslab/bridge/from_long/lab5_11_1_single_20260523_151401.result.json --kind result --check-evidence --json || true
echo '===== LAB5 manifest ====='
oslab-bridge-manifest --trace-dir /srv/oslab/bridge/traces/lab5_11_1_single_20260523_151401 --task-id lab5_11_1_single_20260523_151401 --mode single_prompt >/tmp/lab5_manifest_path.txt
cat /tmp/lab5_manifest_path.txt
jq '{schema_version,task_id,mode,long_result,final,stages}' /srv/oslab/bridge/traces/lab5_11_1_single_20260523_151401/manifest.json || true
echo '===== latest schema ack downgraded ====='
jq '{task_id,status,summary,evidence_paths,runtime,known_risks}' /srv/oslab/bridge/from_long/schema_ack3_20260523_155002.result.json || true