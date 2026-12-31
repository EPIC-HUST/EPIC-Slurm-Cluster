---
layout: default
title: 控制节点终端
parent: 一般用户
nav_order: 13
---

<a id="命令行访问"></a>

# 控制节点终端

## 从浏览器打开

1. [登录 OOD](01-quick-start.md#1-打开-ood)，打开 **Clusters → EPIC Slurm Cluster Shell Access**。
2. 出现终端提示符后即可输入命令。

已经在本机配置过 [SSH 别名](06-ssh-connect.md)？也可以在本机终端执行 `ssh epic-controller`，完成后输入 `exit` 返回本机。

## 常用命令

下表中的 `12345` 请换成自己的作业号。

| 我想看什么 | 在控制节点运行 |
| --- | --- |
| 分区和节点状态 | `sinfo -s` |
| 自己正在排队或运行的作业 | `squeue -u "$USER"` |
| 作业为什么还没开始 | `scontrol show job 12345`，查看 `Reason` |
| 作业结束状态、耗时和退出码 | `sacct -j 12345 --format=JobID,State,Elapsed,ExitCode` |

## 在哪里运行自己的程序

- 想从命令行提交作业，可以先试[第一个批处理作业](first-batch.md)，再用 [`sbatch` 提交已有脚本](scripts.md#sbatch)。
- 需要边输入命令边检查结果，可以用 [`srun`](scripts.md#srun) 或 **Interactive Apps → Shell** 打开计算节点终端。
