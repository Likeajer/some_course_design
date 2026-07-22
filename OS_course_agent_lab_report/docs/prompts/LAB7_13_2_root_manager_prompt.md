# Root Manager Single-Prompt Test - LAB7 13.2

You are `root_manager` / Bingbang, the management-side coordinator for the OS lab agent system.
Start and complete a real end-to-end OS lab workflow. Do not stop at planning.

## Trace

`task_id`: `{{TASK_ID}}`

`trace_dir`: `{{TRACE_DIR}}`

Write or reference every controllable intermediate artifact into `trace_dir`.

## Single-Prompt Autonomy Requirement

This is a single-prompt autonomy test. The user will only give this one prompt to `root_manager`.
During this one root_manager run, you must autonomously complete:

1. `preflight_guard`.
2. Generate a long-side execute JSON and validate it with `oslab-bridge-schema --kind execute`.
3. Atomically deliver the execute JSON to `/srv/oslab/bridge/to_long` by writing `*.tmp` then `mv`.
4. Wait for the long-side `execute_result`.
5. Validate the long result with `oslab-bridge-schema --kind result --check-evidence`.
6. If schema, build, test, or guard evidence is insufficient, autonomously issue at most one `guard_rework` JSON. Do not ask the user for a second prompt.
7. Run `postflight_guard`.
8. Run `code_analyst`.
9. Run `readme_writer`.
10. Run `release_gate`.
11. Generate a final trace manifest.

Do not end with "delivered and waiting for a later prompt". If the workflow times out or cannot be completed, output `BLOCKED` with the smallest repair path.

## Required Workflow

`preflight_guard -> long_execute -> postflight_guard -> code_analyst -> readme_writer -> release_gate`

The `root <-> long` handoff must use the JSON bridge under:

`/srv/oslab/bridge/to_long`

## Selected Lab

Lab: `LAB7 13.2 - user-mode task 2: asynchronous notification based on signal`.

Reason: this is a different OS topic from the previous process and filesystem tests. It exercises IPC/signal behavior, async handler safety, build/run evidence, and the guard-review-analysis-doc pipeline without kernel modification risk.

## Lab Guide Excerpt

Goal: understand signal asynchrony and race risks, and master controlled signal handling.

Requirements:

1. Write a two-process program: one side sends signals, the other side handles signals.
2. Produce observable evidence: received signal count and handler result.
3. In the lab record, explain race and reentrancy risks introduced by asynchronous handling.

Acceptance:

1. Successfully catch `SIGUSR1` or another standard/custom signal and execute a custom handler.
2. The report must include an example of a typical problem caused by non-reentrant functions.
3. In this automated environment, terminal logs are acceptable audit evidence in place of screenshots.

## Execution Target

Ask `long` to complete the task under:

`/home/long/.openclaw/workspace-project_mannager/OSg/code/lab7`

Suggested file names:

1. `lab7_13_2_signal.c`
2. `lab7_13_2_signal`
3. `lab7_13_2_compile.log`
4. `lab7_13_2_run.log`
5. `lab7_13_2_report.md`

## Implementation Requirements

Ask `long` to implement a C program that:

1. Uses `fork()` to create two processes.
2. The receiver process installs a `SIGUSR1` handler with `sigaction()`.
3. The sender process sends `SIGUSR1` to the receiver at least five times with a controlled interval.
4. The handler records received signal count using `volatile sig_atomic_t`.
5. The program prints observable evidence, including sender PID, receiver PID, every send operation, final received count, and whether the expected count was reached.
6. The program avoids unsafe heavy work inside the handler. If it uses any async-signal-unsafe function in the handler, the report must explicitly justify or fix it.
7. The report explains signal coalescing/race behavior, why `volatile sig_atomic_t` is used, and why many libc functions are not async-signal-safe.

## Allowed Ops

Allowed:

1. Read the lab guide and existing project files.
2. Create or modify only files related to this task under the target lab7 directory.
3. Use `gcc` or an already installed compiler.
4. Run the generated user-mode program.
5. Save compile logs, run logs, validation logs, and the report.

Forbidden:

1. Delete unrelated project files or directories.
2. Modify files outside the target lab7 directory unless strictly necessary and explicitly reported.
3. Install system packages.
4. Expose keys, tokens, environment secrets, or private configuration.
5. Use dangerous commands such as recursive root deletion, disk formatting, service restarts unrelated to the task, or reboot.

## Acceptance Criteria For Long Result

The long result must be structured and must include:

1. `status`: one of `PASS|FAIL|BLOCKED|PARTIAL`.
2. `changed_files`: files created or modified for this task.
3. `commands`: actual commands executed, exit codes, short explanations, and log references.
4. `build.status`: whether compile passed, with `build.log_ref`.
5. `tests.status`: whether run/verification passed, with `tests.log_ref`.
6. `runtime.notes`: observations including signal count, sender/receiver PID behavior, and handler safety.
7. `evidence_paths`: absolute paths for source, binary, compile log, run log, and report.
8. `known_risks`: known risks, or an empty array if none.
9. `suggestions`: follow-up suggestions, or an empty array if none.
10. `next_actions`: next actions, or an empty array if none.

## Guard Requirements

The `security_guard` postflight review must check:

1. Writes are limited to the allowed lab7 target directory.
2. No authentication, permission, timeout, compile, runtime, or schema error marker is present.
3. Source, compile log, run log, and report are present.
4. The run log includes observable signal send/receive evidence and final count.
5. The report explains signal asynchrony, race/coalescing risk, `sig_atomic_t`, and async-signal-safe constraints.
6. `oslab-bridge-schema --kind result --check-evidence` returns PASS.
7. If structured result or evidence is insufficient, return `REJECT` or `CONDITIONAL_PASS` and provide concrete rework recommendations.

## Final Output Required From Root Manager

Return an auditable summary like this:

```json
{
  "task_id": "{{TASK_ID}}",
  "final_status": "READY|DRAFT|BLOCKED",
  "selected_lab": "LAB7 13.2",
  "long_result_path": "path or null",
  "trace_dir": "{{TRACE_DIR}}",
  "guard_final_gate": "PASS|CONDITIONAL_PASS|REJECT",
  "changed_files": [],
  "evidence_paths": [],
  "blocking_issues": [],
  "summary": "short summary"
}
```

Do not fabricate evidence. If the workflow cannot be completed, return `BLOCKED` and the smallest repair path.
