#!/usr/bin/env bash
set -u
echo '===== service/tools ====='
systemctl is-active long-bridge-worker.service || true
ls -lah /usr/local/bin/oslab-bridge-schema /usr/local/bin/oslab-bridge-manifest /usr/local/bin/long-bridge-worker.sh
echo '===== rework schema verdicts ====='
oslab-bridge-schema /srv/oslab/bridge/traces/rework_negative_20260523_155700/05_guard_rework.json --kind execute --json || true
oslab-bridge-schema /srv/oslab/bridge/from_long/direct_rework_20260523_160416.result.json --kind result --json || true
echo '===== root docs markers ====='
grep -n 'original_task\|Root-Side Validation Gates\|guard_rework 必须' /root/.openclaw/agents/main/SOUL.md /root/.openclaw/workspace/WORKFLOW_guard_analyst_writer.md /root/.openclaw/workspace/BRIDGE_JSON_SCHEMA.md || true
echo '===== negative test final ====='
jq . /srv/oslab/bridge/traces/rework_negative_20260523_155700/11_manager_final.out.json || true
echo '===== direct rework result ====='
jq '{task_id,status,summary,known_risks,suggestions,next_actions}' /srv/oslab/bridge/from_long/direct_rework_20260523_160416.result.json || true