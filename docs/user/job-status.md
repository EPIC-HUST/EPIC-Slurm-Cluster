---
layout: default
title: 作业管理与日志
parent: 一般用户
nav_order: 8
---

# 作业管理与日志

用提交时返回的作业号查找记录，以下以 `12345` 为例。

<a id="status"></a>

## 还在排队，还是已经跑完？

在 OOD 首页看 **My Jobs**，点 **Active Jobs** 展开详情。想用命令行，打开[控制节点终端](07-cmd-access.md)。第一条命令查活动作业，第二条查运行记录。

```bash
squeue -u "$USER"
sacct -j 12345 --format=JobID%24,JobName,State%24,ExitCode,Elapsed,NodeList%40,AllocTRES%80
```

| 看到的状态 | 下一步 |
| --- | --- |
| `PENDING` / `PD` | 还没开始运行，先查[等待原因](03-queue.md)。 |
| `RUNNING` / `R` | 资源已分配，到日志里看程序进度。 |
| `COMPLETED` | 主脚本正常退出，核对实际结果。有时只运行了模板自带的测试命令。 |
| `FAILED` | 看退出码和错误日志中的第一条报错。 |
| `CANCELLED` | 作业被取消，确认是否要从保存的检查点继续。 |
| `TIMEOUT` | 已到时限。检查耗时和检查点，再决定是否增加 `--time`。 |

`sacct` 中先看主作业那行，再核对 `.batch` 和各个步骤。`ExitCode` 冒号前是退出码，后面是信号编号。`0:0` 通常表示正常退出。若列表刚刷新还没有记录，稍后用同一个编号再查一次。

<a id="logs"></a>

## 找到这一次的日志

作业还在运行时，下面的命令可查 `WorkDir`、`StdOut` 和 `StdErr`，分别是工作目录、标准输出和标准错误的路径。控制器清理旧记录后，需要回到提交脚本或 OOD 目录查路径。

```bash
scontrol show job 12345
```

| 提交方式 | 去哪里找 |
| --- | --- |
| Job Composer | 在作业目录找 `.out` 和 `.err`，自定义绝对路径时按脚本指定的位置找。 |
| Project Manager | 打开项目目录，查 Launcher 的输出与工作流子目录。 |
| JupyterLab 等交互应用 | 在 **My Interactive Sessions** 找到会话，打开会话输出目录。 |
| Script | 在目标主机查脚本写入的目录。[示例脚本](scripts.md#script)按作业号和数组下标分别保存结果。 |
| `sbatch` | 核对提交命令和脚本里的 `--output`、`--error`、`--chdir`。 |

`%x` 会变成作业名，`%j` 是作业号。数组日志常用 `%A` 代表主作业号、`%a` 代表子任务下标。比如 `parameter-sweep-12345-2.err` 对应数组第 2 个子任务。在日志所在目录运行以下命令，一条查普通训练的进度，一条查数组任务的报错。

```bash
tail -n 40 gpu-train-12345.out
tail -n 40 parameter-sweep-12345-2.err
```

如果日志在计算节点的 `/home` 或 `/workspace`，请用该节点的 [Shell](interactive-apps.md) 或已授权的 [SSH](06-ssh-connect.md) 查看。路径相同的控制节点主目录里没有这份日志。
{: .pg-note }

## 把结果下载到本机

`.out` 和 `.err` 是运行日志。模型与指标的位置由程序决定。先看日志打印的保存路径，遇到相对路径时要考虑程序启动前执行过的 `cd`。

- 按[第一次 GPU 训练](first-training.md#download)提交的作业，在控制节点从 `results/作业号/metrics.csv` 取回这次的结果。
- 使用 Project Manager 时，在项目的 **Open in files app** 中打开本次输出目录，选中文件并点 **Download**。
- 结果只在计算节点时，有 SSH 权限可用 [scp](06-ssh-connect.md#transfer)。只有 Slurm 权限时，在该节点的 [Shell](interactive-apps.md) 中把小结果复制到自己的 OOD 共享目录，再从控制节点取回。大文件请先确认可用的传输方式。

例如，下面两段分开执行。把 `12345` 和源文件换成实际作业号与路径。**在计算节点的 Shell 中**复制小结果。

```bash
shared="/srv/epic/ood/users/$USER/ondemand/data/sys"
cp "$HOME/epic-fit/metrics.csv" "$shared/metrics-12345.csv"
```

**在控制节点终端中**取回文件。然后打开 OOD 的 **Files**，在个人主目录选中 `metrics-12345.csv`，点击 **Download**。

```bash
shared="/srv/epic/ood/users/$USER/ondemand/data/sys"
cp "$shared/metrics-12345.csv" "$HOME/metrics-12345.csv"
```

<a id="cancel"></a>

## 取消或重新提交

在 **Active Jobs** 取消作业，或在控制节点执行 `scancel 12345`。刷新列表，确认该作业已退出队列。

重新提交时保存修改后的脚本，点 **Submit**。每次提交都会生成新的作业号。

**数组任务请核对下标。** `scancel 12345_2` 只取消下标 2，`scancel 12345` 会取消这个数组中所有仍在排队或运行的子任务。
{: .pg-warn }
