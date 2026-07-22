# 公开仓库结构

```text
.
├── README.md
├── main.pdf
├── docs/
│   ├── LIGHTHOUSE_AGENT_ARCHITECTURE.md
│   ├── CLOUD_WORKSPACE_INDEX.md
│   ├── BRIDGE_JSON_SCHEMA.md
│   ├── LONG_BRIDGE_EXECUTION_GUIDE.md
│   ├── WORKFLOW_guard_analyst_writer.md
│   ├── SOUL*.md
│   └── prompts/
├── tools/
│   ├── bridge_schema.py
│   ├── bridge_manifest.py
│   ├── release_gate.py
│   ├── root_finalize.py
│   ├── task_status.py
│   ├── wait_task.py
│   ├── long-bridge-worker*.sh
│   └── oslab-qemu-runner/
└── evidence/
    ├── cloud_status_snapshot.json
    ├── latest_cloud_check.json
    ├── middle_report_task_cards.json
    └── lab7_t1_cloud_*.txt
```

## 为什么这样发布

本仓库需要公开“工程结构”，因此保留了多智能体协作、bridge、worker、release gate 和云端状态快照等核心材料。

同时，我们不公开以下内容：

- 报告 `.tex` 拆分源文件。
- 截图原始池。
- 源码归档目录。
- 课程原始 PDF。
- 个人 docx/PPT 草稿。
- 云端私钥或凭据。

这样处理后，读者可以理解系统如何组织、如何运行、如何审计，但仓库不会变成课程资料、临时文件和实验源码的大杂烩。
