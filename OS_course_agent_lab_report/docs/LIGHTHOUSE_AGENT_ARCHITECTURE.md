# Lighthouse 多智能体工程架构

本项目开源的是一套面向操作系统实验的人在环多智能体协作流程。它不是通用 Agent 平台，也不是完全自动化替代人工的系统；它的目标更具体：让 AI 辅助修改内核代码时，能够留下可执行、可审计、可复盘的工程证据。

## 角色划分

系统采用控制平面和执行平面分离。

- `root/bingbang`：控制平面。负责理解任务、拆解目标、派发 JSON 请求、汇总状态，不直接替执行端宣布成功。
- `long`：执行平面。负责在 Lighthouse 云端真实修改代码、编译、运行 QEMU、保存日志并返回结果。
- `security_guard`：审计角色。检查回包状态、命令、日志路径、危险输出和缺失证据，避免把失败或证据不足包装成 PASS。
- `code_analyst`：代码分析角色。任务通过后解释关键代码路径和操作系统原理。
- `readme_writer`：文档角色。整理 README、prompt 记录、terminal verification 和实验分析。

## Bridge 通信

跨实例通信采用 JSON bridge：

```text
/srv/oslab/bridge/
  to_long/        # root/bingbang 投递任务请求
  from_long/      # long 返回执行结果
  archive/        # 历史请求与返工记录
  logs/           # worker/guard 运行日志
```

每个任务回包要求包含：

- `status`
- `changed_files`
- `commands`
- `build log`
- `test/QEMU log`
- `evidence paths`
- `missing_markers`
- `forbidden_matches`

这样做的意义是把“AI 说完成了”改造成“机器上有什么命令、日志和 marker 能证明完成了”。

## Release Gate

实验运行结果不只看编译是否成功。我们在流程里加入了门禁判断：

- 编译失败不能包装成 PASS。
- QEMU timeout 既不能直接算 PASS，也不能简单算 FAIL，需要结合 required markers。
- `panic`、`fatal`、`BorrowMutError` 等 forbidden markers 会触发审计。
- 状态允许保留 `PASS`、`PARTIAL`、`BLOCKED/DEFERRED`，不强行把所有任务写成圆满完成。

## 保留下来的核心文件

- `docs/BRIDGE_JSON_SCHEMA.md`
- `docs/LONG_BRIDGE_EXECUTION_GUIDE.md`
- `docs/WORKFLOW_guard_analyst_writer.md`
- `docs/SOUL*.md`
- `tools/bridge_schema.py`
- `tools/release_gate.py`
- `tools/root_finalize.py`
- `tools/long-bridge-worker.patched.sh`
- `tools/oslab-qemu-runner/`
- `evidence/*.json`

这些文件构成了 Lighthouse 释放之后仍可追溯的工程核心。
