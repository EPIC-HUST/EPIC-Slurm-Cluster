---
layout: default
title: 作业管理
parent: 管理员指南
nav_order: 2
---

<a id="任务管理"></a>

# 作业管理

用户说「昨晚提交的训练还没跑起来」，先要到 **Job ID**。同一个名字的作业可以提交多次，作业号能把队列、记账记录和日志对应起来。以下命令在[控制节点终端](../user/07-cmd-access.md)执行。

## 查看任务

用实际用户名替换 `visitor`。不确定作业号时，先查这个用户的活动作业。查看整个集群可以直接运行 `squeue`。

```bash
squeue -u visitor
```

假设要核对的作业号是 `12345`。还在队列里时，看 `scontrol` 的详细记录。已经离开队列时，直接看 `sacct`。

```bash
scontrol show job 12345
sacct -j 12345 --format=JobID,User,Account,Partition,State,ExitCode,Elapsed,AllocTRES%80
```

| 查到的状态 | 如何判断 |
| --- | --- |
| `PENDING` | 看 `Reason`、`ReqTRES`、`TimeLimit` 和分区。资源不足、优先级靠后和节点不可用的处理方式不同，见[排队原因](../troubleshooting/01-job-pending.md)。 |
| `RUNNING` | 核对 `NodeList`、`AllocTRES` 和已运行时间。请用户在对应节点或应用中查看日志是否还在更新。 |
| `FAILED`、`TIMEOUT` 或 `OUT_OF_MEMORY` | 对照主作业和 `.batch` 步骤的退出码、申请时限、内存和错误日志，参见[作业失败](../troubleshooting/02-job-failed.md)。 |
| `COMPLETED` 但没有结果 | 看运行时长、脚本实际执行的命令和输出路径。特别短的作业可按[瞬间完成](../troubleshooting/17-job-finishes-immediately.md)排查。 |

`squeue` 里没有记录，只说明当前查询没有匹配的活动作业。记账服务不可用时，先查 [SlurmDBD](../troubleshooting/09-slurmdbd.md)，不要据此让用户重复提交。
{: .pg-note }

## 取消和重排任务

先核对作业号、所有者和操作范围，记录处理原因并通知用户。对数组作业，先确认需要处理整个数组还是其中一个元素。下面两种操作按情况选一种。

- **停止作业**时，执行 `scancel 12345`。作业可能短暂显示 `COMPLETING`，等它离开队列后，用 `sacct` 核实最终状态。
- **用原脚本重新排队**时，先确认批处理作业允许重排、输入文件仍可用、脚本能从头执行，再运行 `scontrol requeue 12345`。用 `squeue -j 12345` 查看新的等待或运行状态。

重排会让脚本从头执行，可能覆盖已有产物。需要修改资源参数或修正脚本时，请用户保存好结果，修改后重新提交，记录新的作业号。
{: .pg-warn }

## 任务统计

今天有哪些作业、各自分到了什么资源，可以从记账记录查到。`-X` 只列作业分配记录，避免把每个作业步骤重复算进去。

```bash
sacct -X --starttime=today --format=JobID,User,Account,Partition,State,Elapsed,AllocTRES%80
```

| 想回答的问题 | 命令 |
| --- | --- |
| 本月各账户和用户累计使用多少资源 | `sreport cluster AccountUtilizationByUser start=$(date +%Y-%m-01) end=now` |
| 用户与账户的公平共享份额和历史用量如何 | `sshare --all --long` |
| 等待中的作业优先级由哪些部分组成 | `sprio` |

## 资源使用沟通

申请了几张卡和程序实际用了多少算力是两件事。结合运行日志和监控，和用户一起估算下一次的 CPU、GPU、内存与时间需求。第一次运行的训练可以先跑一个小批次，长作业提前安排日志和断点保存。交互调试结束后提醒用户主动结束会话。

同一分区有多名用户同时受影响，或节点处于 `DOWN`、`DRAIN` 时，记录节点和等待原因，转交[系统运维](../troubleshooting/12-node-state.md)排查。
