---
layout: default
title: 提交任务
parent: 一般用户
nav_order: 3
---

# 提交任务

在 [OOD 首页](dashboard.md)的 **Node Status** 选择已获 Slurm 授权的主机。

## 先选择合适的入口

| 你手头的任务 | 推荐入口 | 提交后去哪里 |
| --- | --- | --- |
| 本机有 Python 文件，还需上传、配环境、取结果 | [第一次 GPU 训练](first-training.md) | 在共享目录核对日志，把结果下载到本机 |
| 写笔记本、调试程序、看训练曲线 | [交互应用](interactive-apps.md) | **My Interactive Sessions** 连接会话 |
| 一次训练、批量试参数 | [Job Composer](job-composer.md) | 打开作业目录，查每次的输出和错误日志 |
| 预处理、训练、评测按顺序执行 | [Project Manager](project-manager.md) | 在项目中看各阶段状态和结果 |
| 脚本里已有 `#SBATCH` 资源申请 | [命令行 sbatch](scripts.md#sbatch) | 记下作业号，按输出路径查日志 |
| 计算节点上已有 Bash 脚本，想用表单申请资源 | [Script](scripts.md#script) | 按数组下标看每个子任务的结果 |

还没有脚本？可以先[跑通第一个批处理作业](first-batch.md)，只用 1 个 CPU 核。

<a id="1-打开-job-composer"></a>
<a id="2-作业目录"></a>
<a id="3-编辑-jobsh"></a>
<a id="4-选择工作目录并准备日志目录"></a>
<a id="内置模板"></a>
<a id="gpu单卡或多卡任务"></a>
<a id="array批量运行多个任务"></a>
<a id="1-创建项目并上传文件"></a>
<a id="2-从示例模板创建项目"></a>
<a id="3-创建-launcher"></a>
<a id="4-用环境变量给脚本传参数"></a>
<a id="5-从-project-manager-启动作业"></a>
<a id="6-使用-workflow-串联多个作业"></a>
<a id="project-manager-和-job-composer-的区别"></a>
<a id="提交"></a>
<a id="查看状态"></a>
<a id="查看日志和最终状态"></a>
<a id="取消和重新提交"></a>

## 提交和查看结果

提交成功后会生成作业号。用它[查看状态](job-status.md#status)、[读取日志](job-status.md#logs)或[取消作业](job-status.md#cancel)。
