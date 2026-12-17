---
layout: default
title: 控制节点终端
parent: 用户指南
nav_order: 12
---

<a id="命令行访问"></a>

# 控制节点终端

查队列、提交脚本、看作业记录时，打开控制节点终端即可。想查看计算节点上的文件、调试 CUDA 或跑程序，请先通过 Slurm 申请资源。

## 从浏览器打开

1. [登录 OOD](01-quick-start.md#1-打开-ood)，打开 **Clusters → EPIC Slurm Cluster Shell Access**。
2. 在网页终端执行 `hostname`，确认返回 `epic-cluster-controller-01` 或对应的完整域名。
3. 输入 `pwd` 查看当前目录。这里的主目录属于控制节点，计算节点有自己的[本地文件和环境](05-storage.md)。

已经在本机配置过 [SSH 别名](06-ssh-connect.md)？也可以在本机终端执行 `ssh epic-controller`，完成后输入 `exit` 返回本机。

## 选一条命令试试

下表中的 `12345` 请换成自己的作业号。

| 我想看什么 | 在控制节点运行 |
| --- | --- |
| 分区和节点状态 | `sinfo -s` |
| 自己正在排队或运行的作业 | `squeue -u "$USER"` |
| 作业为什么还没开始 | `scontrol show job 12345`，查看 `Reason` |
| 作业结束状态、耗时和退出码 | `sacct -j 12345 --format=JobID,State,Elapsed,ExitCode` |

如果 `squeue` 只显示表头，说明查询时没有活动作业。已结束的作业请按编号[查看记录和日志](job-status.md)。

## 在哪里运行自己的程序

- 想从命令行提交作业，可以先试[第一个批处理作业](first-batch.md)，再用 [`sbatch` 提交已有脚本](scripts.md#sbatch)。
- 需要边输入命令边检查结果，可以用 [`srun`](scripts.md#srun) 或 **Interactive Apps → Shell** 打开计算节点终端。

控制节点负责门户和集群管理。请把训练、数据预处理和其他计算任务交给计算节点运行。
{: .pg-warn }
