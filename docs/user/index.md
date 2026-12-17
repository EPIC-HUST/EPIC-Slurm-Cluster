---
layout: default
title: 用户指南
nav_order: 4
has_children: true
has_toc: false
---

<a id="用户文档"></a>

# 用户指南

第一次用集群，可以先[跑一个短实验](start.md)。已经登录了？打开 [OOD 首页](dashboard.md)，看看你能用哪些主机、还有多少存储空间。

<a id="用户使用文档"></a>

## 准备实验

| 我想知道 | 从这里开始 |
| --- | --- |
| 数据放在哪台机器上？ | [选存储位置，配置 Python 环境和缓存](05-storage.md) |
| 一张显卡能和别人一起用吗？ | [选共享 GPU、完整 GPU 和 CPU 核数](04-shared-resources.md) |
| 在哪里输入 Slurm 命令？ | [打开控制节点终端](07-cmd-access.md) |
| 怎样用本地 VS Code 编辑远程文件？ | [用 SSH 连接计算节点](06-ssh-connect.md) |

## 提交和跟踪

先看[提交任务](02-jobs.md)比较各个入口，也可以直接选熟悉的工具。

- [交互应用](interactive-apps.md)适合在浏览器里运行笔记本、调试代码和看曲线。
- [Job Composer](job-composer.md)可以从模板提交训练或并行试验几组参数。
- [Project Manager](project-manager.md)适合复用脚本、串联多个阶段。
- [脚本提交](scripts.md)介绍 `sbatch`、`srun` 和网页里的 Script。

提交后，记下作业号。等待时看[排队与优先级](03-queue.md)，运行后到[作业管理与日志](job-status.md)查看进度、取消作业或核对结果。

## 常见故障查询

[作业排队](../troubleshooting/01-job-pending.md) · [运行失败](../troubleshooting/02-job-failed.md) · [会话连不上](../troubleshooting/03-interactive-app.md) · [看不到 GPU](../troubleshooting/04-gpu-visibility.md) · [磁盘空间不足](../troubleshooting/05-disk-space.md)
