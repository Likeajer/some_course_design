# Bridge JSON Schema and Operations

本文档固化 `root` 管理侧与 `long` 执行侧之间的 JSON bridge 协议。

核心原则：
1. 同一 Claw 内部协作走 session。
2. 跨 Claw / 跨用户 / 跨部门通信必须走 JSON。
3. `bingbang/root_manager` 负责任务生成、派发、验收与汇总。
4. `long` 负责真实执行：代码编写、编译、运行、测试。
5. `security_guard` 负责执行结果进入分析和文档阶段前的风险、健壮性与证据门禁。

## Paths

```text
/srv/oslab/bridge/to_long
/srv/oslab/bridge/from_long
/srv/oslab/bridge/archive
/srv/oslab/bridge/run
/srv/oslab/bridge/logs/long-bridge-worker.log
/srv/oslab/bridge/validation
```

## Required Compatibility Fields

当前 `long-bridge-worker.sh` 已验证依赖以下字段：

```text
task_id
from_department
to_department
goal
```

新 schema 可以增加字段，但不得删除这些兼容字段。

## Execute Request: root -> long

```json
{
  "schema_version": "oslab.bridge.v1",
  "task_id": "LAB1-001",
  "stage": "execute",
  "from_department": "root",
  "to_department": "long",
  "lab": "LAB1",
  "star_level": "**",
  "goal": "Build and test LAB1, then return evidence.",
  "allowed_ops": ["read", "edit", "build", "test"],
  "forbidden_ops": ["delete", "expose_secret", "install_system_package"],
  "acceptance": [
    "build command executed",
    "test command executed",
    "result JSON returned",
    "evidence paths included"
  ],
  "evidence_required": [
    "commands",
    "build_log",
    "test_log",
    "changed_files"
  ],
  "payload": {
    "lab_dir": "/home/long/.openclaw/workspace/os_lab/LAB1",
    "instructions": "Do not delete files. Do not expose secrets."
  },
  "timestamp": "ISO8601"
}
```

## Execute Result: long -> root

```json
{
  "schema_version": "oslab.bridge.v1",
  "task_id": "LAB1-001",
  "stage": "execute_result",
  "from_department": "long",
  "to_department": "root",
  "status": "PASS",
  "summary": "Build and tests passed.",
  "changed_files": [
    "relative/path/to/file.c"
  ],
  "commands": [
    {
      "cmd": "make",
      "exit_code": 0,
      "summary": "build passed",
      "log_ref": "/srv/oslab/bridge/logs/LAB1-001-build.log"
    }
  ],
  "build": {
    "status": "PASS",
    "warnings": [],
    "log_ref": "/srv/oslab/bridge/logs/LAB1-001-build.log"
  },
  "tests": {
    "status": "PASS",
    "passed": 0,
    "failed": 0,
    "log_ref": "/srv/oslab/bridge/logs/LAB1-001-test.log"
  },
  "runtime": {
    "status": "PASS",
    "notes": []
  },
  "evidence_paths": [
    "/srv/oslab/bridge/logs/LAB1-001-build.log",
    "/srv/oslab/bridge/logs/LAB1-001-test.log"
  ],
  "known_risks": [],
  "suggestions": [],
  "next_actions": [],
  "timestamp": "ISO8601"
}
```

## Guard Rework: root -> long

当 `security_guard` 发现 long 回包存在风险、缺证据、构建/测试不可信或状态误判时，由 `root_manager` 将返工包退回 long。

```json
{
  "schema_version": "oslab.bridge.v1",
  "task_id": "LAB1-001",
  "stage": "guard_rework",
  "from_department": "root",
  "to_department": "long",
  "final_gate": "REJECT",
  "overall_risk": "P1",
  "blocking_issues": [
    {
      "id": "ISSUE-001",
      "severity": "P1",
      "finding": "test log is missing, so PASS cannot be verified",
      "evidence": "execute_result.tests.log_ref is empty",
      "fix": "rerun tests and return stdout/stderr log path"
    }
  ],
  "recommendations": [
    "Return command list with exit codes",
    "Attach build and test logs",
    "Do not enter code_analyst stage until guard passes"
  ],
  "original_task": {
    "schema_version": "oslab.bridge.v1",
    "task_id": "LAB1-001",
    "stage": "execute",
    "from_department": "root",
    "to_department": "long",
    "goal": "Original task payload needed for actionable rework."
  },
  "next_route": "return_to_long",
  "timestamp": "ISO8601"
}
```

`guard_rework` 必须携带 `original_task` 或足够完整的 `payload`。否则 long 只能返回 `BLOCKED`，因为执行侧无法知道要对哪个实验、哪个目录、哪些证据做最小修复。

兼容规则：如果 root_manager 以 `stage=execute` 重新投递返工包，但 `goal` 以 `REWORK:` 开头，或 `payload.rework_reason` / `payload.instructions` 含 `GUARD_REWORK`，long worker 会按返工处理，并将结果写为：

```text
/srv/oslab/bridge/from_long/<task_id>.rework.result.json
```

## Atomic Delivery Rule

不要直接在 `to_long` 中写最终 JSON 文件。必须先写临时文件，再用 `mv` 原子投递。

推荐方式：

```bash
TASK_ID="LAB1-001"
TMP="/tmp/${TASK_ID}.json"
DST="/srv/oslab/bridge/to_long/${TASK_ID}.json"

cat > "$TMP" <<'JSON'
{
  "schema_version": "oslab.bridge.v1",
  "task_id": "LAB1-001",
  "stage": "execute",
  "from_department": "root",
  "to_department": "long",
  "goal": "Build and test LAB1."
}
JSON

sudo chgrp oslab "$TMP"
sudo chmod 664 "$TMP"
sudo mv "$TMP" "$DST"
```

原因：
1. `long-bridge-worker` 使用 `inotifywait` 监听 `close_write` / `moved_to`。
2. 直接在 `to_long` 写文件可能导致事件漏检或读取半成品。
3. `tmp -> mv` 可以确保 worker 只看到完整 JSON。

## Schema Validation Commands

root 与 long 两侧都应使用同一组校验工具：

```bash
oslab-bridge-schema /path/to/execute.json --kind execute --json
oslab-bridge-schema /path/to/result.json --kind result --check-evidence --json
oslab-bridge-manifest --trace-dir /srv/oslab/bridge/traces/<task_id> --task-id <task_id> --mode single_prompt
```

规则：
1. execute 校验 `FAIL`：不得投递。
2. result 校验 `FAIL`：不得进入 analyst/writer，必须 `guard_rework` 或 `BLOCKED`。
3. result 状态为 `PASS` 时，必须有 `commands[]` 和 `evidence_paths[]`。
4. `build.status=PASS` 必须有真实存在且非空的 `build.log_ref`。
5. `tests.status=PASS` 必须有真实存在且非空的 `tests.log_ref`。
6. 每个 trace 最终必须生成 `manifest.json`。

## Worker Status Hardening

`long-bridge-worker.sh` 不得只因为 OpenClaw 命令退出码为 0 就判定任务 `PASS`。

以下错误标记必须导致 `FAIL` 或至少 `CONDITIONAL_PASS`：

```text
HTTP 401
authentication_error
invalid api key
permission denied
timeout
rate limit
ECONNREFUSED
EADDRINUSE
schema validation failed
```

建议结果判定顺序：
1. JSON schema 不合法 -> `FAIL`
2. `to_department != long` -> `FAIL`
3. OpenClaw 命令超时 -> `TIMEOUT`
4. 输出包含认证/权限/运行时错误 -> `FAIL`
5. agent_text 可解析且声明 `status=PASS`，并且没有错误标记 -> `PASS`
6. agent_text 缺失或不完整 -> `PARTIAL`

## Verified E2E Record

2026-05-23 完成过一次修复后的端到端验证：

```text
task_id: e2e_after_key_20260523_105029
result: PASS
path: /srv/oslab/bridge/from_long/e2e_after_key_20260523_105029.result.json
summary: model connectivity confirmed, agent responsive
auth error check: no 401/authentication_error/invalid api key
```

该记录说明：
1. `root -> to_long -> long worker -> long agent -> from_long -> root` 链路可用。
2. MiniMax 凭据修复后，long 执行侧可正常调用模型。
3. 后续仍需修 worker 的假 PASS 判定。

## Feishu Command Template

用户在飞书中应优先指挥 `bingbang/root_manager`：

```text
冰梆，启动 OS 实验任务。

实验编号：
实验目录：
星级：
目标：
允许操作：
禁止操作：
验收标准：
是否允许 long 修改代码：
最终输出格式：

请按 preflight_guard -> long_execute -> postflight_guard -> code_analyst -> readme_writer -> release_gate 流程执行。
```
