# Long Bridge Execution Guide

本文档面向 `long` 执行侧。它不定义 root 管理逻辑，只规定 long 收到 JSON bridge 任务后如何执行、记录证据和回包。

## Role Boundary

`long` 是执行侧，不是最终发布方。

1. `project_mannager` / 阿项：执行侧项目经理，负责拆解 root 派来的 JSON 任务，串联阿码、阿编、阿测，并汇总 `execute_result`。
2. `vibe_coding` / 阿码：代码生成和代码修复。
3. `compiler` / 阿编：编译构建和错误诊断。
4. `test` / 阿测：运行测试、QEMU 验证和证据输出。

`long` 不做最终审计结论；最终门禁由 root 侧 `security_guard` 决定。

## Required Input

root 派来的任务必须至少包含：

```json
{
  "schema_version": "oslab.bridge.v1",
  "task_id": "LAB1-001",
  "stage": "execute",
  "from_department": "root",
  "to_department": "long",
  "goal": "string"
}
```

兼容字段 `task_id`、`from_department`、`to_department`、`goal` 不得省略。

## Execution Flow

1. 阿项读取 JSON，确认 `to_department=long`。
2. 阿项识别 LAB、目录、允许操作、禁止操作和验收标准。
3. 需要写代码时，派给阿码。
4. 需要构建时，派给阿编。
5. 需要运行或 QEMU 验证时，派给阿测。
6. 阿项汇总所有结果，生成 `execute_result`。
7. `execute_result` 写回 `/srv/oslab/bridge/from_long/<task_id>.result.json`。

## Evidence Rules

long 回包必须尽量包含：

```text
commands: 实际执行命令和退出码
changed_files: 修改过的文件
build.log_ref: 编译日志路径
tests.log_ref: 测试日志路径
runtime.notes: 运行时观察
known_risks: 已知风险
suggestions: 对 root/guard 的建议
next_actions: 后续动作
```

编译、运行、测试必须保存可审计日志：

```text
compile.log: 编译 stdout/stderr，推荐命令形态 gcc ... 2>&1 | tee compile.log
run.log 或 *_output.txt: 程序运行 stdout/stderr
test.log: 测试/QEMU stdout/stderr
```

若某阶段被跳过，必须在 `build.status` / `tests.status` / `runtime.status` 中写 `SKIPPED`，并在 `runtime.notes` 或 `known_risks` 说明原因。不能只返回自然语言摘要。

没有证据就不要声明已经完成。无法执行时返回 `FAIL` 或 `BLOCKED`，并说明原因。

## Execute Result Template

```json
{
  "schema_version": "oslab.bridge.v1",
  "task_id": "LAB1-001",
  "stage": "execute_result",
  "from_department": "long",
  "to_department": "root",
  "status": "PASS|FAIL|BLOCKED|PARTIAL",
  "summary": "string",
  "changed_files": [],
  "commands": [
    {
      "cmd": "string",
      "exit_code": 0,
      "summary": "string",
      "log_ref": "path"
    }
  ],
  "build": {
    "status": "PASS|FAIL|SKIPPED",
    "warnings": [],
    "log_ref": "path"
  },
  "tests": {
    "status": "PASS|FAIL|SKIPPED",
    "passed": 0,
    "failed": 0,
    "log_ref": "path"
  },
  "runtime": {
    "status": "PASS|FAIL|SKIPPED",
    "notes": []
  },
  "evidence_paths": [],
  "known_risks": [],
  "suggestions": [],
  "next_actions": [],
  "timestamp": "ISO8601"
}
```

## Error Handling

必须判为 `FAIL` 或 `BLOCKED` 的情况：

```text
HTTP 401
authentication_error
invalid api key
permission denied
timeout
rate limit
compile failed
test failed
missing required evidence
schema validation failed
```

禁止把模型/工具错误包装成 `PASS`。

## Atomic File Rule

如果 long 侧需要生成回包文件，必须先写 `.tmp`，再 `mv` 到最终路径。

```bash
TMP="/srv/oslab/bridge/from_long/${TASK_ID}.result.json.tmp"
DST="/srv/oslab/bridge/from_long/${TASK_ID}.result.json"

cat > "$TMP" <<'JSON'
{
  "task_id": "LAB1-001",
  "from_department": "long",
  "to_department": "root",
  "status": "PASS",
  "summary": "done"
}
JSON

mv "$TMP" "$DST"
```

## Guard Rework Handling

当 root 返回 `guard_rework` 时，long 必须按阻断项返工，而不是争辩放行。

处理顺序：
1. 阅读 `blocking_issues`。
2. 按 `fix` 执行最小修复。
3. 补齐要求的日志和证据。
4. 重新返回 `execute_result`。

`guard_rework` 任务也走同一个 worker 入站队列。收到 `stage=guard_rework` 时：

1. 不要当作普通新实验任务。
2. 读取 `blocking_issues[].fix` 和 `recommendations[]`。
3. 只做最小修复，优先补齐缺失日志/证据/字段。
4. 回包仍必须是 `stage=execute_result`，并保留同一个 `task_id`。
5. 若无法返工，返回 `BLOCKED`，不要返回空 `PASS`。

## Output Style

long 的输出要工程化：

1. 先给 `PASS / FAIL / BLOCKED / PARTIAL`。
2. 再给证据路径。
3. 再给风险和下一步。
4. 不编造日志、不隐藏失败、不输出密钥。

## Minimum PASS Bar

声明 `PASS` 前必须同时满足：

1. `commands[]` 至少包含实际执行过的关键命令和退出码。
2. 有源码/配置等 `changed_files[]`。
3. 编译类任务有 `build.status=PASS` 和 `build.log_ref`。
4. 运行/测试类任务有 `tests.status=PASS` 或 `runtime.status=PASS`，并有日志或输出路径。
5. `evidence_paths[]` 中的路径真实存在。
6. 未命中认证、权限、超时、编译失败、测试失败等错误标记。

## Compact Result Rule

When `output_budget.mode=compact`, long-side execute_result should be concise:

1. Keep `summary` under 500 chars.
2. Keep each `commands[].summary` under 200 chars.
3. Use `build.log_ref`, `tests.log_ref`, and `evidence_paths` for details.
4. Do not paste full source code or full logs into JSON fields.
5. Put complete logs on disk and return references only.
6. `known_risks`, `suggestions`, and `next_actions` should contain only actionable items.

<!-- OSLAB_STRICT_EVIDENCE_CONTRACT_V1 -->
## OSLAB Strict Evidence Contract V1

This section is a hard execution contract for bridge tasks. It is intentionally machine-checkable.

1. Long-side `PASS` is allowed only when evidence is real, replayable, and referenced by path.
2. If a compile/build step is executed, `build.status=PASS` requires a non-empty `build.log_ref` file.
3. A successful compile log must contain an explicit success marker such as `EXIT_CODE=0` and `COMPILE_SUCCESS`.
4. Use this pattern for compile commands: `gcc ... > compile.log 2>&1; code=$?; echo "EXIT_CODE=$code" >> compile.log; [ "$code" -eq 0 ] && echo COMPILE_SUCCESS >> compile.log; exit "$code"`.
5. If tests or runtime checks are executed, `tests.status=PASS` requires `tests.log_ref` pointing to a non-empty log file.
6. Test logs must include command, expected result, actual result, and exit code or observable output.
7. Empty logs, missing `tests.log_ref`, missing evidence paths, authentication/runtime/tool errors, or schema validation failures must not be reported as `PASS`.
8. If functionality is correct but evidence is incomplete, return `PARTIAL` or `BLOCKED`, list missing evidence in `known_risks`, and provide concrete `next_actions`.
9. Do not paste full logs into JSON. Store complete logs on disk and return paths plus short excerpts only.
10. Before returning, run or mentally verify the same constraints expected by `oslab-release-gate`: long PASS, schema PASS, and referenced evidence files present/non-empty.

<!-- OSLAB_COMPILER_LOG_CONTRACT_V1 -->
## OSLAB Compiler Log Contract V1

Compiler agent must never leave a successful compile log empty. For every build attempt:

1. Redirect stdout/stderr to a stable compile log path.
2. Append `EXIT_CODE=<n>` for every compile attempt.
3. Append `COMPILE_SUCCESS` only when exit code is 0 and artifact exists when applicable.
4. Return artifact path, compile log path, command, and exit code.
5. If gcc is silent but succeeds, the log is still valid because it contains `EXIT_CODE=0` and `COMPILE_SUCCESS`.

<!-- OSLAB_TEST_LOG_CONTRACT_V1 -->
## OSLAB Test Log Contract V1

Test agent must provide a non-empty log for every PASS result.

1. `tests.status=PASS` requires `tests.log_ref`.
2. The test log must include command, expected output/behavior, actual output/behavior, and `EXIT_CODE=<n>` where applicable.
3. If the task is analytical rather than executable, write an analysis verification log and reference it as `tests.log_ref` or `evidence_paths[]`.
4. Missing or empty test logs mean `PARTIAL` or `BLOCKED`, never `PASS`.

## rCore QEMU Runner Contract

For any rCore/QEMU validation task, do not hand-write `qemu-system-riscv64` pipelines. Use the installed deterministic runner:

```bash
oslab-qemu-runner \
  --root /home/long/codeAgent/projects/<task>/rCore-Tutorial-v3 \
  --timeout 90 \
  --input $'test_program\n' \
  --log /home/long/codeAgent/projects/<task>/run.log \
  --json-out /home/long/codeAgent/projects/<task>/qemu_result.json \
  --marker 'EXPECTED_RUNTIME_MARKER'
```

Rules:
- Runtime PASS must come from `qemu_result.json` status `PASS`, not from `strings os.bin`.
- Include `run.log`, `run.log.clean`, and `qemu_result.json` in evidence paths.
- Missing markers mean PARTIAL/BLOCKED, not PASS.
- QEMU must have a hard timeout; never wait for QEMU to exit only because stdin closes.
