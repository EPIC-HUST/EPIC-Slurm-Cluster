---
layout: default
title: 一般用户
nav_order: 2
has_children: true
has_toc: false
---

<a id="用户文档"></a>

<a id="用户指南"></a>

# 一般用户

刚拿到账号？打开 [Open OnDemand（OOD）](https://epic-cluster-controller-01:8443/)，用集群用户名和 OOD 独立密码登录。到 [Node Status](dashboard.md) 找 **Access** 带 **Slurm** 的主机，记下完整主机名。只用浏览器就能完成下面三个实验。

## 选一个实验试跑

| 现在想做什么 | 跟着做 | 完成后能看到什么 |
| --- | --- | --- |
| 第一次登录，试试 Python | [在 JupyterLab 运行代码](01-quick-start.md) | 笔记本输出 `55` |
| 提交后关掉网页，再来取结果 | [第一个批处理作业](first-batch.md) | 按作业号找到日志，读到 `Sum = 55` |
| 本机有训练代码，想用集群 GPU | [从上传代码到下载训练结果](first-training.md) | 在计算节点准备环境，在本机打开本次训练的 `metrics.csv` |

<a id="用户使用文档"></a>

## 准备实验

| 我想知道 | 从这里开始 |
| --- | --- |
| 数据放在哪台机器上？ | [选存储位置，配置 Python 环境和缓存](05-storage.md) |
| 一张显卡能和别人一起用吗？ | [选共享 GPU、完整 GPU 和 CPU 核数](04-shared-resources.md) |
| 在哪里输入 Slurm 命令？ | [打开控制节点终端](07-cmd-access.md) |
| 怎样用本地 VS Code 编辑远程文件？ | [用 SSH 连接计算节点](06-ssh-connect.md) |

## 提交和跟踪

按[提交任务](02-jobs.md)选择入口。

- [交互应用](interactive-apps.md)适合在浏览器里运行笔记本、调试代码和看曲线。
- [Job Composer](job-composer.md)可以从模板提交训练或并行试验几组参数。
- [Project Manager](project-manager.md)适合复用脚本、串联多个阶段。
- [脚本提交](scripts.md)介绍 `sbatch`、`srun` 和网页里的 Script。

提交后，记下作业号。等待时看[排队与优先级](03-queue.md)，运行后到[作业管理与日志](job-status.md)查看进度、取消作业或核对结果。

## 常见故障查询

[按现象查找解决方法](problems.md)
