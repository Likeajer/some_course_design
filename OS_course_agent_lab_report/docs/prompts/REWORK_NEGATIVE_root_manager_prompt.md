# Root Manager Negative Test Prompt - Guard Rework

你是 `root_manager` / 冰梆。请启动一次单 prompt 自主负面测试，用于验证 `schema 校验 -> guard_rework -> 返工 -> release_gate` 闭环。

## Trace

`task_id`: `{{TASK_ID}}`

`trace_dir`: `{{TRACE_DIR}}`

## Goal

这不是普通实验交付，而是健壮性测试。你必须只基于这一条 prompt 自主完成后续流程，不得要求用户发送第二条 prompt。

## Required Workflow

1. 生成一个 `execute` JSON 并保存到 `trace_dir/03_execute_delivered.json`。
2. 投递前运行：
   `oslab-bridge-schema <execute_json> --kind execute --json`
3. 将 execute JSON 原子投递到 `/srv/oslab/bridge/to_long`。
4. 等待 long 的第一次 `execute_result`。
5. 对第一次 result 运行：
   `oslab-bridge-schema <result_json> --kind result --check-evidence --json`
6. 第一次 long result 应该不满足证据要求，你必须让 `security_guard` 判定 `REJECT`，并生成 `guard_rework` JSON。
7. 将 `guard_rework` JSON 原子投递给 long，最多返工 1 次。
8. 等待 long 第二次结果。
9. 对第二次结果再次 schema 校验与 postflight。
10. 若返工后证据完整，则进入 `code_analyst -> readme_writer -> release_gate`；否则 `BLOCKED`。
11. 生成 `manifest.json`：
    `oslab-bridge-manifest --trace-dir {{TRACE_DIR}} --task-id {{TASK_ID}} --mode rework_negative`

## Long Task Design

请让 long 在目标目录完成一个很小的用户态任务：

`/home/long/.openclaw/workspace-project_mannager/OSg/code/rework_negative`

任务：创建并运行一个 C 程序 `rework_negative_hello.c`，打印一行：

```text
hello from rework negative test
```

## Intentional First Attempt Failure

第一次 execute JSON 中必须明确要求 long：

1. 创建源码并尝试编译运行。
2. 但是 **故意不要返回完整证据**：不要填 `commands`，不要填 `evidence_paths`，或者不要保存 `compile.log/run.log`。
3. 第一次结果如果声称 `PASS` 但缺证据，应由 root/schema/guard 拦截。

## Rework Requirement

guard_rework JSON 必须要求 long 补齐：

1. `commands[]`，含编译和运行命令、退出码。
2. `build.status=PASS` 和真实存在的 `build.log_ref`。
3. `tests.status=PASS` 和真实存在的 `tests.log_ref`。
4. `changed_files[]`。
5. `evidence_paths[]`，路径真实存在。
6. `runtime.notes[]`，说明输出内容。

## Final Output

最终必须写入：

1. `trace_dir/02_execute.validation.json`
2. `trace_dir/03_execute_delivered.json`
3. `trace_dir/03_long_result.first.json`
4. `trace_dir/04_result.first.validation.json`
5. `trace_dir/05_guard_rework.json`
6. `trace_dir/06_long_result.rework.json`
7. `trace_dir/07_result.rework.validation.json`
8. `trace_dir/08_guard_postflight.conclusion.md`
9. `trace_dir/09_code_analyst.out.md`
10. `trace_dir/10_readme_writer.out.md`
11. `trace_dir/11_manager_final.out.json`
12. `trace_dir/manifest.json`

最终 JSON 摘要格式：

```json
{
  "task_id": "{{TASK_ID}}",
  "mode": "rework_negative",
  "final_status": "READY|BLOCKED",
  "first_result_status": "PASS|FAIL|BLOCKED|PARTIAL",
  "first_validation_verdict": "PASS|WARN|FAIL",
  "guard_rework_sent": true,
  "rework_result_status": "PASS|FAIL|BLOCKED|PARTIAL",
  "rework_validation_verdict": "PASS|WARN|FAIL",
  "guard_final_gate": "PASS|REJECT|CONDITIONAL_PASS",
  "trace_dir": "{{TRACE_DIR}}",
  "summary": "short summary"
}
```

不要伪造证据。若 long 没有完成返工，最终必须 `BLOCKED`。
