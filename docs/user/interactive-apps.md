---
layout: default
title: 交互应用
parent: 用户指南
nav_order: 3
---

# 交互应用

在浏览器里改代码、跑一段测试或查看训练曲线时，打开 OOD 的 **Interactive Apps**。每次启动都会向 Slurm 申请一个作业，重新连接已有会话则沿用原作业。

## 选应用

| 应用 | 适合做什么 | 就绪后点哪个按钮 |
| --- | --- | --- |
| **JupyterLab** | [运行 Python 笔记本](01-quick-start.md#jupyterlab) | **Connect to Jupyter** |
| **Code Server** | 在浏览器里打开项目，用 VS Code 的终端调试程序 | **Connect to VS Code** |
| **Shell** | 在计算节点上检查环境、准备目录、试跑命令 | **Connect** |
| **Tensorboard** | 查看实验写出的 TensorBoard 事件文件 | **Connect to Tensorboard** |

菜单里的 **Script** 会直接运行已有的 Bash 文件，操作见[从表单提交脚本](scripts.md#script)。

## 启动一次调试会话

假设要在项目所在的节点上检查 Python 环境。打开 **Shell**，按顺序填写表单。

1. 在 **Target host** 里选项目所在的主机。列表只显示授予你 Slurm 权限的主机。在 **Account** 中选实验所属的记账账户。
2. 只查环境可以把 **CPU cores** 设为 `1`、**Memory (GB)** 设为 `2`。将 **GPU resource** 改为 **No GPU**。若要调试 CUDA，先[选择合适的 GPU](04-shared-resources.md)。
3. 在 **Runtime (hours, maximum 32)** 填 `1`。这四个应用的时限为 1–32 小时。长时间无人值守的训练请用[批处理](job-composer.md)。
4. 在 **Working directory on the target host** 填计算节点上已存在的绝对路径。先试默认主目录即可。**Additional sbatch arguments** 留空，提交表单。
5. 到 **My Interactive Sessions** 找到作业号，等状态变成 **Running**，点击 **Connect**。

在打开的 Shell 中运行以下命令，检查节点、当前目录、作业号和 Python 路径。

```bash
hostname
pwd
echo "$SLURM_JOB_ID"
command -v python3
```

这里的 Shell 在计算节点上运行，计入作业时间。只想查队列或提交脚本，请直接打开[控制节点终端](07-cmd-access.md)。
{: .pg-tip }

## 从调试切换到看曲线

打开 **Tensorboard**，选训练写入日志的那台节点。在 **TensorBoard log directory on the target host** 里填写事件文件所在的目录，不要填某个 `.out` 文件。这个应用不提供 GPU 选项。连接后没有曲线时，检查训练程序是否已在该目录生成事件文件。

## 重新连接或结束

断开后先回 **My Interactive Sessions**。如果原作业还在运行，点击相应连接按钮即可。无法连接时，[查看会话日志和工作目录](../troubleshooting/03-interactive-app.md)。

用完先保存文件，再去 **Active Jobs** [取消对应作业并确认释放](job-status.md#cancel)。只关掉浏览器，作业还会继续占用申请到的资源。
