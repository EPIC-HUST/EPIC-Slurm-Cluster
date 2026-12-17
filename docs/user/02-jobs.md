---
layout: default
title: 提交任务
parent: 用户指南
nav_order: 2
---

# 提交任务

在 [OOD 首页](dashboard.md)的 **Node Status** 中先找标有 **Slurm** 的主机。每台主机对应一个分区。实验环境和数据如果都放在某台主机的本地磁盘上，记得选回那台主机。

## 先选择合适的入口

| 你手头的任务 | 推荐入口 | 提交后去哪里 |
| --- | --- | --- |
| 写笔记本、调试程序、看训练曲线 | [交互应用](interactive-apps.md) | **My Interactive Sessions** 连接会话 |
| 一次训练、批量试参数 | [Job Composer](job-composer.md) | 打开作业目录，查每次的输出和错误日志 |
| 预处理、训练、评测按顺序执行 | [Project Manager](project-manager.md) | 在项目中看各阶段状态和结果 |
| 脚本里已有 `#SBATCH` 资源申请 | [命令行 sbatch](scripts.md#sbatch) | 记下作业号，按输出路径查日志 |
| 计算节点上已有 Bash 脚本，想用表单申请资源 | [Script](scripts.md#script) | 按数组下标看每个子任务的结果 |

还没有脚本？可以先[跑通第一个批处理作业](first-batch.md)，只用 1 个 CPU 核。

## 使用 Job Composer 提交任务

<a id="1-打开-job-composer"></a>
<a id="2-作业目录"></a>
<a id="3-编辑-jobsh"></a>
<a id="4-选择工作目录并准备日志目录"></a>

从[创建模板副本](job-composer.md#create)开始，编辑 `job.sh`，确认[程序和日志各自的目录](job-composer.md#paths)后再提交。

<a id="内置模板"></a>
<a id="gpu单卡或多卡任务"></a>
<a id="array批量运行多个任务"></a>

用 [GPU training job](job-composer.md#gpu) 配置一次训练，或用 [Parameter sweep array job](job-composer.md#array) 让每个子任务处理一行参数。

## 使用 Project Manager 管理项目

<a id="1-创建项目并上传文件"></a>
<a id="2-从示例模板创建项目"></a>
<a id="3-创建-launcher"></a>
<a id="4-用环境变量给脚本传参数"></a>
<a id="5-从-project-manager-启动作业"></a>
<a id="6-使用-workflow-串联多个作业"></a>
<a id="project-manager-和-job-composer-的区别"></a>

要反复运行同一套脚本，可以[建立项目和上传文件](project-manager.md#create)，为每个阶段[配置 Launcher 和参数](project-manager.md#launcher)，再用 [Workflow 串联作业](project-manager.md#workflow)。只有一个独立脚本时，Job Composer 的模板已经够用。

## Script App 和命令行提交

用 [Script](scripts.md#script) 时，在网页里填写资源，脚本接收作业号、数组下标、主机和目录参数。用命令行时，[`sbatch`](scripts.md#sbatch) 把脚本交给队列，[`srun`](scripts.md#srun) 可以临时打开一个计算节点终端。

## 提交和查看结果

<a id="提交"></a>
<a id="查看状态"></a>
<a id="查看日志和最终状态"></a>
<a id="取消和重新提交"></a>

拿到作业号后，按它[查状态](job-status.md#status)、[找日志](job-status.md#logs)或[取消并重新提交](job-status.md#cancel)。如果长时间停在 `PENDING`，先看[等待原因](03-queue.md)。
