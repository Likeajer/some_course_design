# 云端 Lighthouse 工作区索引

Lighthouse 云服务器已经释放。本文件记录本地快照中保留下来的云端工程骨架，便于开源读者理解当时的执行环境。

## 云端路径约定

```text
/home/long/codeAgent/projects/
  lab*-t*/        # 每个实验的独立执行工作区

/srv/oslab/bridge/
  to_long/        # 任务请求
  from_long/      # 执行回包
  archive/        # 历史归档
  logs/           # worker 日志
```

## 实验工作区快照

本地报告快照中保留了以下云端实验目录索引：

```text
lab0-t1
lab0-t3-reverify
lab1-t1
lab1-t3-reverify
lab2-t1
lab2-t2
lab2-t4
lab2-t7
lab3-t3
lab3-t4
lab3-t5
lab3-t7
lab4-t1
lab4-t2
lab5-t1
lab5-t2
lab5-t3
lab5-t4
lab6-t3-rework
lab6-t4
lab6-t5
lab6-t8
lab7-t1
lab7-t3
lab7-t5
```

## 文档类型

云端任务通常会留下以下材料：

- `prompt_record.md`：任务如何拆解、如何向 Agent 描述问题。
- `terminal_verification.md`：人工运行核验记录。
- `os_principle_analysis.md`：结合操作系统原理解释结果。
- `README.md`：任务完成后的说明。
- `*.result.json`：bridge 返回的机器可读执行回包。

## 状态快照

仓库中的 `evidence/` 目录保留了部分机器可读状态：

- `cloud_status_snapshot.json`
- `latest_cloud_check.json`
- `middle_report_task_cards.json`
- `lab7_t1_cloud_check.txt`
- `lab7_t1_cloud_logs.txt`

这些文件不是完整云端磁盘镜像，但足以证明任务执行、状态统计和审计流程曾经存在。
