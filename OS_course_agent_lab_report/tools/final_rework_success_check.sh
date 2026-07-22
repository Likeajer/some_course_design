#!/usr/bin/env bash
set -u
install -m 644 /tmp/WORKFLOW_guard_analyst_writer.md /root/.openclaw/workspace/WORKFLOW_guard_analyst_writer.md
install -m 644 /tmp/BRIDGE_JSON_SCHEMA.md /root/.openclaw/workspace/BRIDGE_JSON_SCHEMA.md
echo '===== service ====='
systemctl is-active long-bridge-worker.service || true
echo '===== rework result ====='
jq '{task_id,status,summary,commands,build,tests,runtime,evidence_paths}' /srv/oslab/bridge/from_long/rework_negative_20260523_161004.rework.result.json || true
echo '===== rework schema ====='
oslab-bridge-schema /srv/oslab/bridge/from_long/rework_negative_20260523_161004.rework.result.json --kind result --check-evidence --json || true
echo '===== evidence files ====='
ls -lah /home/long/.openclaw/workspace-project_mannager/OSg/code/rework_negative/rework_negative_hello.c /home/long/.openclaw/workspace-project_mannager/OSg/code/rework_negative/rework_negative_hello /home/long/.openclaw/workspace-project_mannager/OSg/code/rework_negative/compile.log /home/long/.openclaw/workspace-project_mannager/OSg/code/rework_negative/run.log || true
echo '===== docs markers ====='
grep -n 'REWORK:\|rework.result' /root/.openclaw/workspace/WORKFLOW_guard_analyst_writer.md /root/.openclaw/workspace/BRIDGE_JSON_SCHEMA.md || true