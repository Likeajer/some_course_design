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

OPENCLAW_TIMEOUT=120
POLL_INTERVAL=2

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

has_error_marker() {
    local text="$1"
    echo "${text}" | grep -Eiq 'HTTP 401|authentication_error|invalid api key|permission denied|timeout|rate limit|ECONNREFUSED|EADDRINUSE|schema validation failed'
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

    if ! acquire_lock "${task_id}"; then
        log_warn "Task ${task_id} already locked, skipping"
        return 0
    fi

    local stdout_log="${LOG_DIR}/${task_id}.stdout.log"
    local stderr_log="${LOG_DIR}/${task_id}.stderr.log"
    local result_file="${OUT_DIR}/${task_id}.result.json"
    local tmp_result="${OUT_DIR}/${task_id}.result.json.tmp"

    local status="PASS"
    local summary=""
    local created_at
    created_at="$(date '+%Y-%m-%dT%H:%M:%SZ')"

    local start_time
    start_time=$(date +%s)

    local task_payload
    task_payload="$(cat "${input_file}")"

    local prompt="Task JSON:
${task_payload}

You are a bridge worker. Process the above task and respond ONLY with a JSON object containing:
- \"summary\": string (brief description of what was done)
- \"status\": \"PASS\" or \"FAIL\"
No other text."

    local session_id="bridge_${task_id}_$$"

    # Capture stdout and stderr separately
    local openclaw_stdout=""
    local exit_code=0

    set +e
    openclaw_stdout=$(timeout ${OPENCLAW_TIMEOUT} openclaw agent \
        --session-id "${session_id}" \
        --message "${prompt}" \
        --json 2>"${stderr_log}" 2>&1)
    exit_code=$?
    set -e

    local end_time
    end_time=$(date +%s)
    local duration=$((end_time - start_time))

    echo "${openclaw_stdout}" > "${stdout_log}"

    log_info "OpenClaw exit_code=${exit_code}, duration=${duration}s"

    # Parse JSON from openclaw output
    local agent_text=""
    if [[ ${exit_code} -eq 124 ]]; then
        status="FAIL"
        summary="Task timed out after ${OPENCLAW_TIMEOUT}s"
    elif [[ ${exit_code} -ne 0 ]]; then
        status="FAIL"
        summary="OpenClaw execution failed (exit ${exit_code})"
    else
        # Extract JSON from mixed output
        local openclaw_json
        openclaw_json=$(extract_json_output "${openclaw_stdout}")
        
        log_info "Extracted JSON length: ${#openclaw_json}"
        
        if [[ -z "${openclaw_json}" ]]; then
            status="FAIL"
            summary="No JSON found in agent output"
        elif ! echo "${openclaw_json}" | jq empty 2>/dev/null; then
            status="FAIL"
            summary="Invalid JSON extracted from agent output"
        else
            agent_text=$(echo "${openclaw_json}" | jq -r '.result.payloads[0].text // empty' 2>/dev/null)
            
            log_info "agent_text: ${agent_text:0:200}"
            
            if [[ -z "${agent_text}" ]]; then
                status="FAIL"
                summary="No response text in agent output"
            else
                local parsed_summary
                local parsed_status
                parsed_summary=$(echo "${agent_text}" | jq -r '.summary // empty' 2>/dev/null)
                parsed_status=$(echo "${agent_text}" | jq -r '.status // empty' 2>/dev/null)
                
                if [[ -n "${parsed_summary}" ]]; then
                    summary="${parsed_summary}"
                else
                    summary="Processed: ${agent_text:0:200}"
                fi
                if has_error_marker "${agent_text}" || has_error_marker "${openclaw_stdout}"; then
                    status="FAIL"
                    summary="Execution error marker detected: ${summary:0:180}"
                elif [[ "${parsed_status}" == "FAIL" ]]; then
                    status="FAIL"
                fi
            fi
        fi
    fi

    local from_dept
    from_dept="$(get_from_department "${input_file}")"
    [[ -z "${from_dept}" ]] && from_dept="unknown"

    if ! jq -n \
        --arg task_id "${task_id}" \
        --arg from_dept "long" \
        --arg to_dept "root" \
        --arg status "${status}" \
        --arg summary "${summary}" \
        --arg created_at "${created_at}" \
        --arg stdout "$(cat "${stdout_log}" | head -c 3000)" \
        --arg stderr "$(cat "${stderr_log}" | head -c 500)" \
        '{
            task_id: $task_id,
            from_department: $from_dept,
            to_department: $to_dept,
            status: $status,
            summary: $summary,
            created_at: $created_at,
            logs: { out: $stdout, err: $stderr }
        }' > "${tmp_result}"; then
        log_error "Failed to build result JSON for ${task_id}"
    fi

    if ! mv "${tmp_result}" "${result_file}"; then
        log_error "Failed to atomically move result for ${task_id}"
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

    mkdir -p "${LOG_DIR}" "${RUN_DIR}"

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
