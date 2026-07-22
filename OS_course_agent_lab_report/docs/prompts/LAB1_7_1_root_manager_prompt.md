# Root Manager Test Prompt - LAB1 7.1

你是 `root_manager` / 冰梆。请现在启动一次真实 OS 实验流水线测试，不要只做计划。

## Trace

`task_id`: `{{TASK_ID}}`

`trace_dir`: `{{TRACE_DIR}}`

请把你能控制的关键中间产物写入或引用到 `trace_dir`，至少包括：

1. 派发给 `long` 的 execute JSON。
2. `security_guard` preflight 结论。
3. `long` 返回的 execute_result JSON 路径或内容摘要。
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

实验：`LAB1 7.1 ⋆ 任务 1：目录遍历与文件名展示`

选择原因：这是一个 Linux 用户态小任务，不需要修改内核、不需要安装系统包，适合验证 root 管理侧与 long 执行侧的完整协作链路。

## Lab Guide Excerpt

目标：熟悉 Linux 用户态基本 I/O 接口与目录项遍历机制，理解“文件名展示”背后的系统调用与库封装关系。

要求：

1. 实现 Linux 应用程序，输出当前工作目录下所有文件/目录名称。
2. 允许使用标准库接口，如 `opendir/readdir` 或等价方案。
3. 需在实验记录中说明 `opendir/readdir` 对应的系统调用含义。
4. 输出格式需清晰，每行一个名称或使用序号。

验收检查：

1. 程序能正确打印当前目录下所有文件/目录名称，无遗漏或乱码。
2. 报告中正确指出 `opendir/readdir` 底层调用的 Linux syscall，如 `getdents64`。

## Execution Target

请让 `long` 执行侧在以下目录完成任务：

`/home/long/.openclaw/workspace-project_mannager/OSg/code/lab1`

建议文件名：

1. `lab1_7_1_listdir.c`
2. `lab1_7_1_output.txt`
3. 如需实验记录，可写 `lab1_7_1_report.md`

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

`long` 回包必须包含：

1. `status`: `PASS|FAIL|BLOCKED|PARTIAL`。
2. `changed_files`: 本次新增或修改文件。
3. `commands`: 实际执行命令、退出码、简短说明。
4. `build.status`: 编译是否通过。
5. `tests.status`: 运行/验证是否通过。
6. `runtime.notes`: 程序运行观察，包括输出是否每行一个目录项。
7. `evidence_paths`: 编译日志、运行输出、源码路径、实验记录路径。
8. `known_risks`: 已知风险，没有则空数组。
9. `suggestions`: 对后续完善的建议，没有则空数组。

## Guard Requirements

`security_guard` postflight 必须检查：

1. 是否只在允许目录内写文件。
2. 是否没有认证、权限、timeout、编译失败、测试失败等错误标记。
3. 是否有源码、编译日志、运行输出、实验记录或说明。
4. 是否说明 `opendir/readdir` 与 `getdents64` 的关系。
5. 如果证据不足，必须 `REJECT` 或 `CONDITIONAL_PASS`，并给出返工建议。

## Final Output Required From Root Manager

请最终给出一个可审核摘要，格式如下：

```json
{
  "task_id": "{{TASK_ID}}",
  "final_status": "READY|DRAFT|BLOCKED",
  "selected_lab": "LAB1 7.1",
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
