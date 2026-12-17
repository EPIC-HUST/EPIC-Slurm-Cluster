---
layout: default
title: 术语与命令速查
parent: 附录
nav_order: 1
---

# 术语与命令速查

看到作业号就能开始查。下面的命令在 [OOD 的控制节点终端](../user/07-cmd-access.md)运行。请用自己的作业号替换 `12345`，用目标主机的完整分区名替换示例里的节点名。

## 查作业

| 想知道什么 | 命令 | 看哪里 |
| --- | --- | --- |
| 我的作业还在排队吗 | `squeue -u "$USER"` | `PD` 是等待，`R` 是运行。等待时看原因列。 |
| 申请了多少资源 | `scontrol show job 12345` | 对照 `ReqTRES`、`AllocTRES` 和 `TimeLimit`。 |
| 已经结束的作业跑了多久 | `sacct -j 12345 --format=JobID,State,ExitCode,Elapsed,NodeList` | 比较作业和各步骤的状态、退出码和耗时。 |
| 目标节点能接收作业吗 | `sinfo -p epic-cluster-compute-rtx4070-01 -N -l` | 看节点状态，`DRAIN` 或 `DOWN` 时请查看[节点故障](../troubleshooting/12-node-state.md)。 |

想结束作业时先核对 ID，在 **Active Jobs** 中找到对应行再取消。`scancel 12345` 也会直接取消指定作业，未保存的计算进度可能丢失。详见[作业和日志](../user/job-status.md)。

## 认清门户上的几个名字

| 名称 | 在 EPIC 中指什么 |
| --- | --- |
| OOD（Open OnDemand） | 登录后使用文件、终端和应用的网页门户。 |
| Interactive Apps（IAPP） | 申请计算资源并启动应用的入口。打开会话看 **My Interactive Sessions**，查作业看 **My Jobs**。 |
| PUN | OOD 为每位用户运行的个人 Web Server。重启自己的 PUN 和结束计算作业是两个操作。 |
| 节点与分区 | 节点是计算主机。本站的主机分区以主机全名命名，选分区时也选定了目标机器。 |
| SSH 和 Slurm | SSH 授权允许直连计算节点。Slurm 授权决定能否向该分区提交作业。 |
| UID、GID | Linux 识别用户和组的数字编号。跨机器访问文件时，名字相同仍需核对数字身份。 |

## 读懂调度和资源

| 名称 | 怎么理解 |
| --- | --- |
| Account | Slurm 的记账账户，用于归集用量和应用限额。Linux 用户组另管文件访问。 |
| Association | 把用户、集群、记账账户及分区等关联起来的记账记录。能登录不代表具备目标分区的关联。 |
| QoS | 服务质量策略，可能限制可提交的作业数或可用资源。 |
| Fair-share | 调度器参考历史用量分配优先级的机制之一。详见[排队与优先级](../user/03-queue.md)。 |
| GRES 与 TRES | GRES 用来请求 GPU 等资源。TRES 记录作业申请或分配的可跟踪资源，例如 CPU、内存和 GPU。 |
| shard | 一张 GPU 上的一个调度份额。份额大小因节点而异，不保证固定显存。详见[GPU 共享与 CPU 分配](../user/04-shared-resources.md)。 |

**首页上两种进度条读法不同。** 节点资源条表示剩余量，磁盘配额条表示已用量。想判断某台主机是否适合当前实验，请结合[首页资源状态](../user/dashboard.md)、授权和实际需求一起看。
{: .pg-tip }
