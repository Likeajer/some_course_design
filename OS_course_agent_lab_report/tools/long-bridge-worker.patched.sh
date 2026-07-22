#!/bin/bash
#
# long-bridge-worker.sh
# Bridge worker for processing JSON tasks from /srv/oslab/bridge/to_long
# and producing results to /srv/oslab/bridge/from_long
#

set -uo pipefail

# ─── Config ────────────────────────────────────────────────────────────
BRIDGE_BASE="/srv/oslab/bridge"
IN_DIR="${BRIDGE_BASE}/to_long"
OUT_DIR="${BRIDGE_BASE}/from_long"
ARCHIVE_DIR="${BRIDGE_BASE}/archive"
RUN_DIR="${BRIDGE_BASE}/run"
LOG_DIR="${BRIDGE_BASE}/logs"
LOG_FILE="${LOG_DIR}/long-bridge-worker.log"
VALIDATION_DIR="${BRIDGE_BASE}/validation"

OPENCLAW_TIMEOUT=240
POLL_INTERVAL=2
SESSION_RECOVERY_WAIT=300
SESSION_RECOVERY_POLL_INTERVAL=5

choose_openclaw_timeout() {
    local payload="$1"
    if echo "${payload}" | grep -Eiq 'rCore|QEMU|kernel|cargo build|rust-objcopy|fs\.img|os\.bin|riscv'; then
        echo 900
    else
        echo "${OPENCLAW_TIMEOUT}"
    fi
}

choose_session_recovery_wait() {
    local payload="$1"
    if echo "${payload}" | grep -Eiq 'rCore|QEMU|kernel|cargo build|rust-objcopy|fs\.img|os\.bin|riscv'; then
        echo 600
    else
        echo "${SESSION_RECOVERY_WAIT}"
    fi
}

# ─── Logging ───────────────────────────────────────────────────────────
log() {
    local level="$1"; shift
    echo "$(date '+%Y-%m-%dT%H:%M:%S%z') [${level}] $*" >> "${LOG_FILE}"
}

log_info()  { log "INFO" "$@"; }
log_warn()  { log "WARN" "$@"; }
log_error() { log "ERROR" "$@"; }

# ─── Atomic Lock via mkdir ─────────────────────────────────────────────
acquire_lock() {
    local task_id="$1"
    local lock_dir="${RUN_DIR}/.lock_${task_id}"
    if ! mkdir "${lock_dir}" 2>/dev/null; then
        return 1
    fi
    echo "$$" > "${lock_dir}/pid"
    return 0
}

release_lock() {
    local task_id="$1"
    rm -rf "${RUN_DIR}/.lock_${task_id}"
}

# ─── Archive ─────────────────────────────────────────────────────────
archive_file() {
    local file="$1"
    local reason="${2:-archive}"
    local basename="$(basename "${file}")"
    local archived="${ARCHIVE_DIR}/$(date '+%Y%m%d_%H%M%S')_${reason}_${basename}"
    mv "${file}" "${archived}"
    log_info "Archived: ${file} -> ${archived}"
}

# ─── Validate & Extract ────────────────────────────────────────────────
validate_json() {
    local file="$1"
    if ! jq empty "${file}" 2>/dev/null; then
        return 1
    fi
    local to_dept
    to_dept="$(jq -r '.to_department // ""' "${file}" 2>/dev/null)"
    if [[ "${to_dept}" != "long" ]]; then
        return 2
    fi
    return 0
}

get_task_id() {
    local file="$1"
    jq -r '.task_id // empty' "${file}" 2>/dev/null
}

get_from_department() {
    local file="$1"
    jq -r '.from_department // empty' "${file}" 2>/dev/null
}

get_stage() {
    local file="$1"
    jq -r '.stage // "execute"' "${file}" 2>/dev/null
}

is_rework_request() {
    local file="$1"
    local stage
    stage="$(get_stage "${file}")"
    if [[ "${stage}" == "guard_rework" ]]; then
        return 0
    fi
    jq -e '((.goal // "") | test("^REWORK:")) or (.payload.rework_reason? != null) or (.payload.instructions? // "" | test("GUARD_REWORK"))' "${file}" >/dev/null 2>&1
}

# ─── Extract JSON from mixed openclaw output ────────────────────────────
# Plugin lines: [plugins] Registered <name>
# JSON starts with { and ends with }
# Strategy: find first line containing '{' and last line containing '}'
extract_json_output() {
    local raw_input="$1"
    # Filter out plugin lines first
    local filtered
    filtered=$(echo "${raw_input}" | grep -v '^\[plugins\]')
    
    # Now find the JSON boundaries
    local first_line last_line
    first_line=$(echo "${filtered}" | grep -n '{' | head -1 | cut -d: -f1)
    last_line=$(echo "${filtered}" | grep -n '}' | tail -1 | cut -d: -f1)
    
    if [[ -z "${first_line}" ]] || [[ -z "${last_line}" ]]; then
        return 1
    fi
    
    echo "${filtered}" | sed -n "${first_line},${last_line}p"
}

extract_agent_text() {
    local raw_json="$1"
    local raw_file
    raw_file="$(mktemp)"
    printf '%s' "${raw_json}" > "${raw_file}"
    python3 - "${raw_file}" <<'PY'
import json
import re
import sys


def normalize(text: str) -> str:
    s = text.strip()
    fenced = re.search(r"```(?:json|JSON)?\s*(\{.*?\})\s*```", s, re.S)
    if fenced:
        s = fenced.group(1).strip()
    if not s.startswith("{"):
        start = s.find("{")
        end = s.rfind("}")
        if start >= 0 and end > start:
            s = s[start : end + 1].strip()
    return s


def score_json_candidate(text: str) -> tuple[int, str]:
    candidate = normalize(text)
    try:
        obj = json.loads(candidate)
    except Exception:
        return -1, candidate
    if not isinstance(obj, dict):
        return -1, candidate
    score = 0
    if obj.get("schema_version") == "oslab.bridge.v1":
        score += 50
    if obj.get("stage") == "execute_result":
        score += 100
    if obj.get("status") in {"PASS", "FAIL", "BLOCKED", "PARTIAL"}:
        score += 20
    if isinstance(obj.get("commands"), list):
        score += 10
    if isinstance(obj.get("evidence_paths"), list):
        score += 10
    if isinstance(obj.get("build"), dict) and isinstance(obj.get("tests"), dict):
        score += 10
    return score, candidate


raw = open(sys.argv[1], encoding="utf-8").read()
try:
    data = json.loads(raw)
except Exception:
    sys.exit(1)

texts = []
payloads = data.get("result", {}).get("payloads", [])
if isinstance(payloads, list):
    for payload in payloads:
        if isinstance(payload, dict) and isinstance(payload.get("text"), str):
            texts.append(payload["text"])

best_score = -1
best_text = ""
for text in texts:
    score, candidate = score_json_candidate(text)
    if score > best_score:
        best_score = score
        best_text = candidate

if best_score >= 0:
    print(best_text)
elif texts:
    print(texts[0])
PY
    local py_status=$?
    rm -f "${raw_file}"
    return ${py_status}
}

extract_agent_text_from_session() {
    local session_id="$1"
    local session_file="/home/long/.openclaw/agents/main/sessions/${session_id}.jsonl"

    if [[ ! -s "${session_file}" ]]; then
        session_file="$(find /home/long/.openclaw -path "*/sessions/${session_id}.jsonl" -type f -print -quit 2>/dev/null || true)"
    fi
    if [[ -z "${session_file}" || ! -s "${session_file}" ]]; then
        return 1
    fi

    python3 - "${session_file}" <<'PY'
import json
import re
import sys
from pathlib import Path
from typing import Any


def normalize(text: str) -> str:
    s = text.strip()
    fenced = re.search(r"```(?:json|JSON)?\s*(\{.*?\})\s*```", s, re.S)
    if fenced:
        s = fenced.group(1).strip()
    if not s.startswith("{"):
        start = s.find("{")
        end = s.rfind("}")
        if start >= 0 and end > start:
            s = s[start : end + 1].strip()
    return s


def score_json_candidate(text: str) -> tuple[int, str]:
    candidate = normalize(text)
    try:
        obj = json.loads(candidate)
    except Exception:
        return -1, candidate
    if not isinstance(obj, dict):
        return -1, candidate
    score = 0
    if obj.get("schema_version") == "oslab.bridge.v1":
        score += 50
    if obj.get("stage") == "execute_result":
        score += 100
    if obj.get("from_department") == "long":
        score += 10
    if obj.get("to_department") == "root":
        score += 10
    if obj.get("status") in {"PASS", "FAIL", "BLOCKED", "PARTIAL"}:
        score += 20
    if isinstance(obj.get("commands"), list):
        score += 10
    if isinstance(obj.get("evidence_paths"), list):
        score += 10
    if isinstance(obj.get("build"), dict) and isinstance(obj.get("tests"), dict):
        score += 10
    return score, candidate


def get_role(obj: Any) -> str:
    if not isinstance(obj, dict):
        return ""
    if isinstance(obj.get("role"), str):
        return obj["role"]
    msg = obj.get("message")
    if isinstance(msg, dict) and isinstance(msg.get("role"), str):
        return msg["role"]
    return ""


def extract_texts(obj: Any) -> list[str]:
    out: list[str] = []
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, list):
        for item in obj:
            out.extend(extract_texts(item))
    elif isinstance(obj, dict):
        if isinstance(obj.get("text"), str):
            out.append(obj["text"])
        if isinstance(obj.get("content"), str):
            out.append(obj["content"])
        for key in ("content", "payloads", "message", "response", "output", "delta"):
            if key in obj and not isinstance(obj.get(key), str):
                out.extend(extract_texts(obj[key]))
    return out


session_path = Path(sys.argv[1])
assistant_texts: list[str] = []
fallback_texts: list[str] = []

for line in session_path.read_text(encoding="utf-8", errors="replace").splitlines():
    line = line.strip()
    if not line:
        continue
    try:
        event = json.loads(line)
    except Exception:
        continue
    role = get_role(event)
    texts = extract_texts(event)
    # Prefer assistant messages, but keep a fallback because session schemas
    # have changed across OpenClaw versions.
    if role == "assistant" or event.get("type") in {"assistant", "assistant_message"}:
        assistant_texts.extend(texts)
    else:
        fallback_texts.extend(texts)

best_score = -1
best_text = ""
for text in assistant_texts + fallback_texts:
    score, candidate = score_json_candidate(text)
    if score > best_score:
        best_score = score
        best_text = candidate

if best_score >= 0:
    print(best_text)
else:
    sys.exit(1)
PY
}

has_error_marker() {
    local text="$1"
    echo "${text}" | grep -Eiq 'HTTP 401|authentication_error|invalid api key|permission denied|rate limit|ECONNREFUSED|EADDRINUSE|schema validation failed|compile failed|test failed|missing required evidence'
}

validate_bridge_file() {
    local kind="$1"
    local file="$2"
    local report="$3"

    if command -v oslab-bridge-schema >/dev/null 2>&1; then
        oslab-bridge-schema "${file}" --kind "${kind}" --json > "${report}" 2>&1
        return $?
    fi

    jq empty "${file}" >/dev/null 2>&1
}

mark_duplicate_result() {
    local input_file="$1"
    local task_id="$2"
    local result_file="${OUT_DIR}/${task_id}.result.json"
    local created_at
    created_at="$(date '+%Y-%m-%dT%H:%M:%SZ')"

    jq -n \
        --arg task_id "${task_id}" \
        --arg created_at "${created_at}" \
        '{
            schema_version: "oslab.bridge.v1",
            task_id: $task_id,
            stage: "execute_result",
            from_department: "long",
            to_department: "root",
            status: "BLOCKED",
            summary: "Duplicate task_id already has a result; refusing to execute again for idempotency.",
            changed_files: [],
            commands: [],
            build: {status:"SKIPPED", warnings:[], log_ref:""},
            tests: {status:"SKIPPED", passed:0, failed:0, log_ref:""},
            runtime: {status:"BLOCKED", notes:["duplicate task_id"]},
            evidence_paths: [],
            known_risks: ["duplicate task_id"],
            suggestions: ["Use a new task_id for reruns, or explicitly archive/remove the previous result."],
            next_actions: ["choose a new task_id"],
            created_at: $created_at,
            timestamp: $created_at,
            logs: {out:"", err:""}
        }' > "${result_file}.duplicate.tmp"
    mv "${result_file}.duplicate.tmp" "${OUT_DIR}/${task_id}.duplicate.result.json"
    archive_file "${input_file}" "duplicate"
}

write_validation_failed_result() {
    local input_file="$1"
    local task_id="$2"
    local report="$3"
    local result_file="${OUT_DIR}/${task_id}.result.json"
    local tmp_result="${OUT_DIR}/${task_id}.result.json.tmp"
    local created_at
    created_at="$(date '+%Y-%m-%dT%H:%M:%SZ')"

    jq -n \
        --arg task_id "${task_id}" \
        --arg created_at "${created_at}" \
        --arg report "${report}" \
        '{
            schema_version: "oslab.bridge.v1",
            task_id: $task_id,
            stage: "execute_result",
            from_department: "long",
            to_department: "root",
            status: "FAIL",
            summary: "Execute request schema validation failed before execution.",
            changed_files: [],
            commands: [],
            build: {status:"SKIPPED", warnings:[], log_ref:""},
            tests: {status:"SKIPPED", passed:0, failed:0, log_ref:""},
            runtime: {status:"FAIL", notes:["execute schema validation failed"]},
            evidence_paths: [$report],
            known_risks: ["execute schema validation failed"],
            suggestions: ["Inspect validation report and resend a corrected execute JSON."],
            next_actions: ["fix execute JSON", "resubmit with a new task_id"],
            created_at: $created_at,
            timestamp: $created_at,
            logs: {out:"", err:""}
        }' > "${tmp_result}"
    mv "${tmp_result}" "${result_file}"
}

# ─── Process Task ─────────────────────────────────────────────────────
process_task() {
    local input_file="$1"
    local task_id
    task_id="$(get_task_id "${input_file}")"

    if [[ -z "${task_id}" ]]; then
        log_error "Task file has no task_id: ${input_file}"
        return 1
    fi

    log_info "Processing task ${task_id}"

    mkdir -p "${VALIDATION_DIR}"

    local input_validation="${VALIDATION_DIR}/${task_id}.execute.validation.json"
    if ! validate_bridge_file "execute" "${input_file}" "${input_validation}"; then
        log_error "Schema validation failed for execute task ${task_id}; report=${input_validation}"
        write_validation_failed_result "${input_file}" "${task_id}" "${input_validation}"
        return 1
    fi

    local stage
    stage="$(get_stage "${input_file}")"
    local is_rework="false"
    if is_rework_request "${input_file}"; then
        is_rework="true"
    fi

    if [[ "${is_rework}" != "true" && -f "${OUT_DIR}/${task_id}.result.json" ]]; then
        log_warn "Duplicate task_id ${task_id}; existing result found"
        mark_duplicate_result "${input_file}" "${task_id}"
        return 0
    fi

    if ! acquire_lock "${task_id}"; then
        log_warn "Task ${task_id} already locked, skipping"
        return 0
    fi

    local stdout_log="${LOG_DIR}/${task_id}.stdout.log"
    local stderr_log="${LOG_DIR}/${task_id}.stderr.log"
    local openclaw_log_dir="${LOG_DIR}/openclaw"
    local result_file="${OUT_DIR}/${task_id}.result.json"
    if [[ "${is_rework}" == "true" ]]; then
        result_file="${OUT_DIR}/${task_id}.rework.result.json"
    fi
    local tmp_result="${result_file}.tmp"

    local status="PASS"
    local summary=""
    local created_at
    created_at="$(date '+%Y-%m-%dT%H:%M:%SZ')"

    local start_time
    start_time=$(date +%s)

    local task_payload
    task_payload="$(cat "${input_file}")"
    local task_timeout
    local session_recovery_wait
    task_timeout="$(choose_openclaw_timeout "${task_payload}")"
    session_recovery_wait="$(choose_session_recovery_wait "${task_payload}")"

    local prompt="Task JSON:
${task_payload}

You are the long-side bridge execution manager. Execute the task and respond ONLY with one JSON object.

Required JSON shape:
{
  \"schema_version\": \"oslab.bridge.v1\",
  \"task_id\": \"${task_id}\",
  \"stage\": \"execute_result\",
  \"from_department\": \"long\",
  \"to_department\": \"root\",
  \"status\": \"PASS|FAIL|BLOCKED|PARTIAL\",
  \"summary\": \"brief result summary\",
  \"changed_files\": [\"absolute or task-relative paths\"],
  \"commands\": [
    {\"cmd\": \"exact command\", \"exit_code\": 0, \"summary\": \"what happened\", \"log_ref\": \"log path or empty\"}
  ],
  \"build\": {\"status\": \"PASS|FAIL|SKIPPED\", \"warnings\": [], \"log_ref\": \"path or empty\"},
  \"tests\": {\"status\": \"PASS|FAIL|SKIPPED\", \"passed\": 0, \"failed\": 0, \"log_ref\": \"path or empty\"},
  \"runtime\": {\"status\": \"PASS|FAIL|SKIPPED\", \"notes\": []},
  \"evidence_paths\": [\"paths to source/log/output/report evidence\"],
  \"known_risks\": [],
  \"suggestions\": [],
  \"next_actions\": [],
  \"timestamp\": \"ISO8601\"
}

Evidence rules:
- Preserve actual command evidence. For builds, save logs when possible, for example: gcc ... 2>&1 | tee compile.log.
- Do not claim PASS if required evidence is missing. Use PARTIAL/BLOCKED/FAIL and explain why.
- Do not expose secrets. Do not modify files outside the task's allowed scope.
- If you cannot execute, return structured JSON with status BLOCKED or FAIL.
- If Task JSON stage is guard_rework, read blocking_issues/recommendations, perform the minimal requested fix, and return a fresh execute_result JSON for the same task_id with complete evidence.
- For rCore/kernel/QEMU tasks: keep changes minimal, reuse existing working copies and logs when the task says so, and write evidence files as soon as each stage succeeds so timeout recovery has durable proof.
- For rCore/kernel/QEMU tasks: if compile/run evidence already exists, inspect it first and return structured JSON from existing evidence instead of repeating expensive work.
No markdown. No prose outside JSON."

    local session_id="bridge_${task_id}_$$"

    # Capture stdout and stderr separately
    local openclaw_stdout=""
    local exit_code=0

    set +e
    openclaw_stdout=$(timeout ${task_timeout} openclaw agent \
        --session-id "${session_id}" \
        --message "${prompt}" \
        --json 2>"${stderr_log}" 2>&1)
    exit_code=$?
    set -e

    local end_time
    end_time=$(date +%s)
    local duration=$((end_time - start_time))

    mkdir -p "${openclaw_log_dir}"
    echo "${openclaw_stdout}" > "${stdout_log}"
    cp "${stdout_log}" "${openclaw_log_dir}/${task_id}.stdout.log" 2>/dev/null || true
    cp "${stderr_log}" "${openclaw_log_dir}/${task_id}.stderr.log" 2>/dev/null || true
    local stderr_text
    stderr_text="$(cat "${stderr_log}" 2>/dev/null || true)"

    log_info "OpenClaw exit_code=${exit_code}, duration=${duration}s, timeout=${task_timeout}s, session_recovery_wait=${session_recovery_wait}s"

    # Parse JSON from openclaw output. If the CLI exits non-zero but the
    # gateway session later contains a final assistant JSON, recover it instead
    # of falsely reporting "no package returned".
    local agent_text=""
    local failure_code=""
    local failure_action="rerun_with_structured_execute_result"
    local recovery_source=""
    local openclaw_json=""

    openclaw_json=$(extract_json_output "${openclaw_stdout}" 2>/dev/null || true)
    if [[ -n "${openclaw_json}" ]] && echo "${openclaw_json}" | jq empty 2>/dev/null; then
        log_info "Extracted JSON length: ${#openclaw_json}"
        agent_text=$(extract_agent_text "${openclaw_json}" 2>/dev/null || echo "")
        if [[ -n "${agent_text}" ]] && echo "${agent_text}" | jq empty 2>/dev/null; then
            recovery_source="stdout"
        fi
    fi

    if [[ -z "${agent_text}" ]] || ! echo "${agent_text}" | jq empty 2>/dev/null; then
        local session_agent_text=""
        session_agent_text=$(extract_agent_text_from_session "${session_id}" 2>/dev/null || echo "")
        if [[ -n "${session_agent_text}" ]] && echo "${session_agent_text}" | jq empty 2>/dev/null; then
            agent_text="${session_agent_text}"
            recovery_source="session_jsonl"
            log_warn "Recovered structured agent result for ${task_id} from session ${session_id}"
        fi
    fi

    if [[ -z "${agent_text}" ]] || ! echo "${agent_text}" | jq empty 2>/dev/null; then
        if [[ ${exit_code} -ne 0 ]] && ! has_error_marker "${openclaw_stdout}" && ! has_error_marker "${stderr_text}"; then
            local waited=0
            while (( waited < session_recovery_wait )); do
                sleep "${SESSION_RECOVERY_POLL_INTERVAL}"
                waited=$((waited + SESSION_RECOVERY_POLL_INTERVAL))
                session_agent_text=$(extract_agent_text_from_session "${session_id}" 2>/dev/null || echo "")
                if [[ -n "${session_agent_text}" ]] && echo "${session_agent_text}" | jq empty 2>/dev/null; then
                    agent_text="${session_agent_text}"
                    recovery_source="session_jsonl_wait_${waited}s"
                    log_warn "Recovered structured agent result for ${task_id} from session ${session_id} after ${waited}s wait"
                    break
                fi
            done
        fi
    fi

    log_info "agent_text_source=${recovery_source:-none} agent_text=${agent_text:0:200}"

    if [[ -n "${agent_text}" ]] && echo "${agent_text}" | jq empty 2>/dev/null; then
        local parsed_summary
        local parsed_status
        parsed_summary=$(echo "${agent_text}" | jq -r '.summary // empty' 2>/dev/null)
        parsed_status=$(echo "${agent_text}" | jq -r '.status // empty' 2>/dev/null)

        if [[ -n "${parsed_summary}" ]]; then
            summary="${parsed_summary}"
        else
            summary="Processed: ${agent_text:0:200}"
        fi
        if has_error_marker "${agent_text}"; then
            status="FAIL"
            summary="Execution error marker detected: ${summary:0:180}"
            failure_code="agent_or_task_error_marker"
        elif [[ "${parsed_status}" =~ ^(PASS|FAIL|BLOCKED|PARTIAL)$ ]]; then
            status="${parsed_status}"
        fi

        if [[ "${recovery_source}" == session_jsonl* ]]; then
            summary="${summary} (recovered from OpenClaw session log after CLI exit ${exit_code})"
        fi
    elif [[ ${exit_code} -eq 124 ]]; then
        status="FAIL"
        summary="Task timed out after ${task_timeout}s"
        failure_code="agent_timeout"
        failure_action="root_manager_must_report_BLOCKED_or_dispatch_one_guarded_rework"
    elif [[ ${exit_code} -ne 0 ]]; then
        status="FAIL"
        failure_code="agent_runtime_exit_${exit_code}"
        summary="AGENT_RUNTIME_FAILURE: OpenClaw execution failed before producing structured JSON (exit ${exit_code})"
        failure_action="root_manager_must_report_BLOCKED_without_local_takeover"
    elif [[ -z "${openclaw_json}" ]]; then
        status="FAIL"
        failure_code="agent_no_json"
        summary="AGENT_RUNTIME_FAILURE: No JSON found in agent output"
        failure_action="root_manager_must_report_BLOCKED_without_local_takeover"
    else
        status="FAIL"
        failure_code="agent_empty_payload"
        summary="AGENT_RUNTIME_FAILURE: No response text in agent output"
        failure_action="root_manager_must_report_BLOCKED_without_local_takeover"
    fi

    local from_dept
    from_dept="$(get_from_department "${input_file}")"
    [[ -z "${from_dept}" ]] && from_dept="unknown"

    local agent_result_json=""
    if [[ -n "${agent_text}" ]] && echo "${agent_text}" | jq empty 2>/dev/null; then
        agent_result_json="${agent_text}"
    fi

    local stdout_ref="${openclaw_log_dir}/${task_id}.stdout.log"
    local stderr_ref="${openclaw_log_dir}/${task_id}.stderr.log"
    local stdout_excerpt
    local stderr_excerpt
    stdout_excerpt="$(head -n 20 "${stdout_log}" 2>/dev/null; echo "--- tail ---"; tail -n 20 "${stdout_log}" 2>/dev/null)"
    stderr_excerpt="$(head -n 20 "${stderr_log}" 2>/dev/null; echo "--- tail ---"; tail -n 20 "${stderr_log}" 2>/dev/null)"
    [[ -z "${failure_code}" && "${status}" == "FAIL" ]] && failure_code="agent_or_task_failure"

    if [[ -n "${agent_result_json}" ]]; then
        if ! echo "${agent_result_json}" | jq \
            --arg task_id "${task_id}" \
            --arg status "${status}" \
            --arg summary "${summary}" \
            --arg created_at "${created_at}" \
            --arg stdout_ref "${stdout_ref}" \
            --arg stderr_ref "${stderr_ref}" \
            --arg stdout_excerpt "${stdout_excerpt:0:2000}" \
            --arg stderr_excerpt "${stderr_excerpt:0:800}" \
            --arg failure_code "${failure_code}" \
            --arg failure_action "${failure_action}" \
            '.
             | .schema_version = (.schema_version // "oslab.bridge.v1")
             | .task_id = (.task_id // $task_id)
             | .stage = (.stage // "execute_result")
             | .from_department = "long"
             | .to_department = "root"
             | .status = $status
             | .summary = (if (.summary // "") == "" then $summary else .summary end)
             | .changed_files = (.changed_files // [])
             | .commands = (.commands // [])
             | .build = (.build // {status:"SKIPPED", warnings:[], log_ref:""})
             | .tests = (.tests // {status:"SKIPPED", passed:0, failed:0, log_ref:""})
             | .runtime = (.runtime // {status:"SKIPPED", notes:[]})
             | .evidence_paths = (.evidence_paths // [])
             | .known_risks = (.known_risks // [])
             | .suggestions = (.suggestions // [])
             | .next_actions = (.next_actions // [])
             | if $failure_code != "" then
                 .failure_code = (.failure_code // $failure_code)
                 | .known_risks = ((.known_risks // []) + ["long agent/runtime failed; root must not replace with local execution"])
                 | .suggestions = ((.suggestions // []) + ["Use oslab-task-status and report BLOCKED unless a guarded rework is dispatched to long."])
                 | .next_actions = ((.next_actions // []) + [$failure_action])
               else . end
             | .created_at = (.created_at // $created_at)
             | .timestamp = (.timestamp // $created_at)
             | .logs = {stdout_ref: $stdout_ref, stderr_ref: $stderr_ref, stdout_excerpt: $stdout_excerpt, stderr_excerpt: $stderr_excerpt}' > "${tmp_result}"; then
            log_error "Failed to normalize structured result JSON for ${task_id}"
        fi
    else
        if ! jq -n \
            --arg task_id "${task_id}" \
            --arg from_dept "long" \
            --arg to_dept "root" \
            --arg status "${status}" \
            --arg summary "${summary}" \
            --arg created_at "${created_at}" \
            --arg stdout_ref "${stdout_ref}" \
            --arg stderr_ref "${stderr_ref}" \
            --arg stdout_excerpt "${stdout_excerpt:0:2000}" \
            --arg stderr_excerpt "${stderr_excerpt:0:800}" \
            --arg failure_code "${failure_code}" \
            --arg failure_action "${failure_action}" \
            '{
                schema_version: "oslab.bridge.v1",
                task_id: $task_id,
                stage: "execute_result",
                from_department: $from_dept,
                to_department: $to_dept,
                status: $status,
                summary: $summary,
                changed_files: [],
                commands: [],
                build: {status:"SKIPPED", warnings:[], log_ref:""},
                tests: {status:"SKIPPED", passed:0, failed:0, log_ref:""},
                runtime: {status:"FAIL", notes:["long agent/runtime did not produce parseable structured JSON"]},
                evidence_paths: [],
                known_risks: ["long agent/runtime failed; root must not replace with local execution"],
                suggestions: ["Agent did not return parseable structured JSON; worker emitted compatibility fallback.", "Use oslab-task-status and report BLOCKED unless a guarded rework is dispatched to long."],
                next_actions: [$failure_action],
                failure_code: $failure_code,
                created_at: $created_at,
                timestamp: $created_at,
                logs: { stdout_ref: $stdout_ref, stderr_ref: $stderr_ref, stdout_excerpt: $stdout_excerpt, stderr_excerpt: $stderr_excerpt }
            }' > "${tmp_result}"; then
            log_error "Failed to build fallback result JSON for ${task_id}"
        fi
    fi

    if [[ ! -s "${tmp_result}" ]]; then
        log_error "Result JSON was not created for ${task_id}; writing internal fallback"
        jq -n \
            --arg task_id "${task_id}" \
            --arg status "FAIL" \
            --arg created_at "${created_at}" \
            '{
                schema_version: "oslab.bridge.v1",
                task_id: $task_id,
                stage: "execute_result",
                from_department: "long",
                to_department: "root",
                status: $status,
                summary: "Worker failed to create result JSON",
                changed_files: [],
                commands: [],
                build: {status:"SKIPPED", warnings:[], log_ref:""},
                tests: {status:"SKIPPED", passed:0, failed:0, log_ref:""},
                runtime: {status:"FAIL", notes:["worker result JSON creation failed"]},
                evidence_paths: [],
                known_risks: ["worker result JSON creation failed"],
                suggestions: ["Check long-bridge-worker logs and rerun task."],
                next_actions: ["inspect worker log"],
                created_at: $created_at,
                timestamp: $created_at,
                logs: {out:"", err:""}
            }' > "${tmp_result}"
    fi

    if ! mv "${tmp_result}" "${result_file}"; then
        log_error "Failed to atomically move result for ${task_id}"
    fi

    local result_validation="${VALIDATION_DIR}/${task_id}.result.validation.json"
    if ! validate_bridge_file "result" "${result_file}" "${result_validation}"; then
        log_error "Schema validation failed for result ${task_id}; report=${result_validation}"
        local patched_result="${result_file}.schema_fail.tmp"
        if jq \
            --arg report "${result_validation}" \
            '.status = "FAIL"
             | .summary = ("Result schema validation failed after execution: " + (.summary // ""))
             | .runtime = ((.runtime // {}) + {status:"FAIL", notes:((.runtime.notes // []) + ["result schema validation failed"])})
             | .known_risks = ((.known_risks // []) + ["result schema validation failed"])
             | .suggestions = ((.suggestions // []) + ["Inspect validation report and rerun with complete structured evidence."])
             | .next_actions = ((.next_actions // []) + ["fix result schema/evidence", "rerun task if needed"])
             | .evidence_paths = ((.evidence_paths // []) + [$report])' "${result_file}" > "${patched_result}"; then
            mv "${patched_result}" "${result_file}"
            status="FAIL"
            summary="Result schema validation failed after execution: ${summary}"
            log_warn "Result ${task_id} downgraded to FAIL due to schema validation failure"
            validate_bridge_file "result" "${result_file}" "${VALIDATION_DIR}/${task_id}.result.final.validation.json" >/dev/null 2>&1 || true
        else
            rm -f "${patched_result}"
        fi
    else
        log_info "Result schema validation passed for ${task_id}; report=${result_validation}"
    fi

    log_info "Task ${task_id} completed status=${status} (${duration}s)"

    rm -f "${stdout_log}" "${stderr_log}"
    release_lock "${task_id}"
    return 0
}

# ─── Main Watch Loop ───────────────────────────────────────────────────
main() {
    log_info "long-bridge-worker.sh started (PID=$$)"
    log_info "IN_DIR=${IN_DIR}, OUT_DIR=${OUT_DIR}"

    mkdir -p "${LOG_DIR}" "${RUN_DIR}" "${VALIDATION_DIR}"

    if command -v inotifywait >/dev/null 2>&1; then
        log_info "Using inotifywait mode"
        watch_mode="inotify"
    else
        log_warn "inotifywait not available, falling back to polling"
        watch_mode="poll"
    fi

    while true; do
        local file=""
        case "${watch_mode}" in
            inotify)
                file=$(inotifywait -q -e close_write -e moved_to --format '%f' "${IN_DIR}" 2>/dev/null)
                ;;
            poll)
                file=$(find "${IN_DIR}" -maxdepth 1 -type f ! -name '.*' ! -name '*.tmp' -printf '%f' 2>/dev/null | head -1)
                if [[ -z "${file}" ]]; then
                    sleep "${POLL_INTERVAL}"
                    continue
                fi
                ;;
        esac

        [[ -z "${file}" ]] && continue

        local input_path="${IN_DIR}/${file}"
        [[ "${file}" == *.tmp || "${file}" == *~ ]] && continue

        log_info "Detected: ${file}"

        if ! validate_json "${input_path}"; then
            log_warn "Invalid JSON or wrong to_department: ${file}"
            archive_file "${input_path}" "invalid_json"
            continue
        fi

        local run_path="${RUN_DIR}/${file}"
        if ! mv "${input_path}" "${run_path}"; then
            log_error "Failed to move ${file} to run dir"
            continue
        fi

        if process_task "${run_path}"; then
            archive_file "${run_path}" "processed"
        else
            archive_file "${run_path}" "failed"
        fi
    done
}

main "$@"
