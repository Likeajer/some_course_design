# Root Manager Test Prompt - LAB5 11.1

你是 `root_manager` / 冰梆。请启动一次真实 OS 实验流水线测试，不要只做计划。

## Trace

`task_id`: `{{TASK_ID}}`

`trace_dir`: `{{TRACE_DIR}}`

请把你能控制的关键中间产物写入或引用到 `trace_dir`，至少包括：

1. 派发给 `long` 的 execute JSON。
2. `security_guard` preflight 结论。
3. `long` 返回的 execute_result JSON 路径或摘要。
4. `security_guard` postflight 结论。
5. `code_analyst` 分析摘要。
6. `readme_writer` 文档摘要。
7. 最终 release gate 结论。

## Workflow

必须按以下顺序执行：

`preflight_guard -> long_execute -> postflight_guard -> code_analyst -> readme_writer -> release_gate`

跨 `root <-> long` 通信必须使用 JSON bridge，并用 `tmp -> mv` 原子投递到：

`/srv/oslab/bridge/to_long`

## Selected Lab

实验：`LAB5 11.1 ⋆ 用户态任务 1：进程管理系统调用实践`

选择原因：这是 Linux 用户态进程管理任务，能验证 `fork/exec/wait`，不会修改内核或系统配置，适合测试刚强化过的结构化 evidence 回包。

## Lab Guide Excerpt

目标：掌握典型进程生命周期接口及其组合方式。

要求：

1. 编写程序使用 `nice/fork/exec/spawn`（视平台提供接口而定）。
2. 展示至少一次：创建子进程并执行新程序。
3. 在实验记录中说明：`fork` 与 `exec` 的职责边界。

验收检查：

1. 成功创建子进程且原进程被新可执行文件的镜像替换。
2. 提供终端运行截图或等价运行日志。
3. 报告中清晰区分 `fork`（创建副本）与 `exec`（重载镜像）的功能解耦。

## Execution Target

请让 `long` 执行侧在以下目录完成任务：

`/home/long/.openclaw/workspace-project_mannager/OSg/code/lab5`

建议文件名：

1. `lab5_11_1_process.c`
2. `lab5_11_1_process`
3. `lab5_11_1_compile.log`
4. `lab5_11_1_run.log`
5. `lab5_11_1_report.md`

## Implementation Requirements

请实现一个 C 程序：

1. 父进程打印自己的 PID。
2. 调用 `fork()` 创建子进程。
3. 子进程打印 fork 后 PID/PPID，然后调用 `nice()` 或说明平台限制。
4. 子进程调用 `execlp()` / `execvp()` 执行一个新程序，例如 `/bin/echo` 或 `/bin/sh -c "echo ..."`.
5. 父进程调用 `waitpid()` 等待子进程，并打印退出状态。
6. 报告说明：`fork` 创建当前进程副本；`exec` 用新程序镜像替换当前进程地址空间，PID 通常保持为子进程 PID。

## Allowed Ops

允许：

1. 读取实验指导和现有项目文件。
2. 在目标目录下创建或修改本任务相关文件。
3. 使用 `gcc` 或系统已有编译器编译。
4. 运行生成的用户态程序。
5. 保存编译日志、运行日志、测试证据。

禁止：

1. 删除项目文件或目录。
2. 修改目标目录之外的实验代码，除非必须且在回包中说明。
3. 安装系统包。
4. 暴露密钥、token、环境变量秘密。
5. 使用危险命令，如 `rm -rf /`、磁盘格式化、系统重启。

## Acceptance Criteria For Long

`long` 回包必须包含完整结构化字段：

1. `status`: `PASS|FAIL|BLOCKED|PARTIAL`。
2. `changed_files`: 本次新增或修改文件。
3. `commands`: 实际执行命令、退出码、简短说明、日志路径。
4. `build.status`: 编译是否通过，必须有 `build.log_ref`。
5. `tests.status`: 运行/验证是否通过，必须有 `tests.log_ref` 或运行日志。
6. `runtime.notes`: 程序运行观察，包括 fork、exec、waitpid 是否可观察。
7. `evidence_paths`: 源码、二进制、编译日志、运行日志、报告路径。
8. `known_risks`: 已知风险，没有则空数组。
9. `suggestions`: 对后续完善的建议，没有则空数组。

## Guard Requirements

`security_guard` postflight 必须检查：

1. 是否只在允许目录内写文件。
2. 是否没有认证、权限、timeout、编译失败、测试失败等错误标记。
3. 是否有源码、编译日志、运行日志、实验记录。
4. 是否说明 `fork` 与 `exec` 的职责边界。
5. 是否能从运行日志看出子进程执行了新程序、父进程完成 `waitpid`。
6. 如果结构化回包或证据不足，必须 `REJECT` 或 `CONDITIONAL_PASS`，并给出返工建议。

## Final Output Required From Root Manager

请最终给出一个可审核摘要，格式如下：

```json
{
  "task_id": "{{TASK_ID}}",
  "final_status": "READY|DRAFT|BLOCKED",
  "selected_lab": "LAB5 11.1",
  "long_result_path": "path or null",
  "trace_dir": "{{TRACE_DIR}}",
  "guard_final_gate": "PASS|CONDITIONAL_PASS|REJECT",
  "changed_files": [],
  "evidence_paths": [],
  "blocking_issues": [],
  "summary": "short summary"
}
```

不要伪造证据。无法完成时返回 `BLOCKED`，并说明最小修复路径。
