# Root Manager Test Prompt - LAB6 12.3

你是 `root_manager` / 冰梆。请启动一次真实 OS 实验流水线测试，不要只做计划。

## Trace

`task_id`: `{{TASK_ID}}`

`trace_dir`: `{{TRACE_DIR}}`

请把你能控制的关键中间产物写入或引用到 `trace_dir`。

## Single-Prompt Requirement

这是一次单 prompt 自主流程测试。用户只允许给 root_manager 这一条 prompt。

你必须在本轮 root_manager 执行中自主完成：

1. preflight_guard。
2. execute JSON 生成与 `oslab-bridge-schema --kind execute` 校验。
3. long_execute JSON 原子投递。
4. 等待 long 的 execute_result。
5. `oslab-bridge-schema --kind result --check-evidence` 校验 long 回包。
6. 如 schema/guard 失败，最多自主发起 1 次 guard_rework，不要向用户要第二条 prompt。
7. postflight_guard。
8. code_analyst。
9. readme_writer。
10. release_gate。
11. 生成 `manifest.json`。

严禁停在“已投递，等待后续 prompt”。如果等待或返工超时，最终输出 `BLOCKED`，并说明最小修复路径。

## Workflow

必须按以下顺序执行：

`preflight_guard -> long_execute -> postflight_guard -> code_analyst -> readme_writer -> release_gate`

跨 `root <-> long` 通信必须使用 JSON bridge，并用 `tmp -> mv` 原子投递到：

`/srv/oslab/bridge/to_long`

## Selected Lab

实验：`LAB6 12.3 ⋆⋆ 用户态任务 3：stat 元数据读取与核对`

选择原因：这是 Linux 用户态文件系统任务，能验证 `stat()` 元数据读取、格式化输出、与实际文件属性核对；不会修改内核或系统配置，适合测试文件系统类实验闭环。

## Lab Guide Excerpt

目标：理解文件元数据语义，验证内核/文件系统对元数据的正确导出。

要求：

1. 使用 `stat` 读取 inode 元数据。
2. 与实际文件属性对照（大小、类型、时间戳等视实现支持而定）。
3. 输出格式清晰，并说明无法支持的字段原因（若有）。

验收检查：

1. 终端成功打印并格式化 `stat` 结构体内容。
2. 解析出的 `File Size`、`Inode Number`、`Device ID` 必须与实际文件系统吻合。

## Execution Target

请让 `long` 执行侧在以下目录完成任务：

`/home/long/.openclaw/workspace-project_mannager/OSg/code/lab6`

建议文件名：

1. `lab6_12_3_stat.c`
2. `lab6_12_3_stat`
3. `lab6_12_3_sample.txt`
4. `lab6_12_3_compile.log`
5. `lab6_12_3_run.log`
6. `lab6_12_3_report.md`

## Implementation Requirements

请实现一个 C 程序：

1. 若未传参数，则默认读取 `lab6_12_3_sample.txt`。
2. 若样例文件不存在，创建一个小的样例文件，内容例如 `hello stat metadata`。
3. 调用 `stat()` 获取目标文件元数据。
4. 打印并格式化以下字段：
   - File Path
   - File Size
   - Inode Number
   - Device ID
   - File Type
   - Permissions
   - Link Count
   - UID/GID
   - atime / mtime / ctime
5. 运行时同时调用 `ls -li` 或等价命令核对 inode/size，也可以在报告中记录核对结果。
6. 报告说明 `stat()` 与 inode 元数据含义，并说明哪些字段可能受文件系统/挂载选项影响。

## Allowed Ops

允许：

1. 读取实验指导和现有项目文件。
2. 在目标目录下创建或修改本任务相关文件。
3. 使用 `gcc` 或系统已有编译器编译。
4. 运行生成的用户态程序。
5. 保存编译日志、运行日志、核对日志、报告。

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
6. `runtime.notes`: 程序运行观察，包括 size/inode/device 是否打印并可核对。
7. `evidence_paths`: 源码、二进制、样例文件、编译日志、运行日志、报告路径。
8. `known_risks`: 已知风险，没有则空数组。
9. `suggestions`: 对后续完善的建议，没有则空数组。

## Guard Requirements

`security_guard` postflight 必须检查：

1. 是否只在允许目录内写文件。
2. 是否没有认证、权限、timeout、编译失败、测试失败等错误标记。
3. 是否有源码、编译日志、运行日志、实验记录。
4. 运行日志是否包含 `File Size`、`Inode Number`、`Device ID`。
5. 报告是否解释 `stat()` 与 inode/元数据字段含义。
6. `oslab-bridge-schema --kind result --check-evidence` 是否 PASS。
7. 如果结构化回包或证据不足，必须 `REJECT` 或 `CONDITIONAL_PASS`，并给出返工建议。

## Final Output Required From Root Manager

请最终给出一个可审核摘要，格式如下：

```json
{
  "task_id": "{{TASK_ID}}",
  "final_status": "READY|DRAFT|BLOCKED",
  "selected_lab": "LAB6 12.3",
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
