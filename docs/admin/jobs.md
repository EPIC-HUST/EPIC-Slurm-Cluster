---
layout: default
title: 作业管理
parent: 一般管理员
nav_order: 2
redirect_from:
  - /troubleshooting/07-job-partition.html
---

<a id="任务管理"></a>

# 作业管理

<a id="作业或分区异常"></a>

在[控制节点终端](../user/07-cmd-access.md)执行。示例用户名为 `visitor`，作业号为 `12345`。

<a id="已经取得作业号"></a>

## 查看任务

| 目标 | 命令 |
| --- | --- |
| 查看用户的排队和运行作业 | `squeue -u visitor` |
| 查看作业分配和等待原因 | `scontrol show job 12345` |
| 查看结束状态与退出码 | `sacct -j 12345 --format=JobID,State,ExitCode,Elapsed` |

## 取消和重排任务

| 目标 | 执行 | 确认结果 |
| --- | --- | --- |
| 取消整个作业 | `scancel 12345` | `squeue -j 12345` 不再列出活动作业 |
| 只取消数组中第 2 个子任务 | `scancel 12345_2` | 第 2 个子任务退出队列 |
| 从头重跑原脚本 | `scontrol requeue 12345` | `squeue -j 12345` 显示排队或运行 |

## 任务统计

按作业统计今天的资源分配，`-X` 排除重复的作业步骤。

```bash
sacct -X --starttime=today --format=JobID%24,User,Account,Partition%40,State%24,Elapsed,AllocTRES%80
```

| 想回答的问题 | 命令 |
| --- | --- |
| 本月各账户和用户累计使用多少资源 | `sreport cluster AccountUtilizationByUser start=$(date +%Y-%m-01) end=now` |
| 用户与账户的公平共享份额和历史用量如何 | `sshare --all --long` |
| 等待中的作业优先级由哪些部分组成 | `sprio` |

## 提交时就报错

在[用户目录](index.md#lookup)查看目标节点的「Slurm 提交」权限。权限已生效但提交被拒时，见[账户与分区关联](../troubleshooting/13-association-enforcement.md)。已有作业号时见[作业故障](../troubleshooting/index.md)。
