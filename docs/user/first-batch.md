---
layout: default
title: 第一个批处理作业
parent: 快速入门
nav_order: 2
---

# 第一个批处理作业

把 1 到 10 相加，提交后就能关掉网页，等作业结束再回来读答案。这次用 Bash 算，不需要安装 Python、准备数据或申请显卡。脚本最多运行 5 分钟，排队时间另计。

## 1. 找一台能提交作业的主机

[登录 OOD](01-quick-start.md#1-打开-ood)。在首页 **Node Status** 的 **Access** 栏找一台标有 **Slurm** 的主机。将鼠标停在 **Node** 列的简称上，查看完整主机名。比如 `RTX4070-01` 对应 `epic-cluster-compute-rtx4070-01`。

选择 **Clusters → EPIC Slurm Cluster Shell Access**，打开控制节点终端。在下面的命令中，把示例主机名换成你有权限的那一台，再粘贴到终端运行。

```bash
partition=epic-cluster-compute-rtx4070-01
sinfo -p "$partition"
```

`sinfo` 能列出分区，只说明它存在。若首页只有 **SSH** 标记，请先联系管理员核对 Slurm 授权。

## 2. 把作业交给 Slurm

在同一个终端运行整段命令，包括最后的 `EOF`。它会在你的 OOD 共享目录下新建一个实验目录，打印路径，再将下面的脚本提交给 Slurm。

```bash
work=$(mktemp -d "/srv/epic/ood/users/$USER/ondemand/data/sys/first-job.XXXXXX") &&
printf 'Directory: %s\n' "$work" &&
sbatch --partition="$partition" --chdir="$work" <<'EOF'
#!/usr/bin/env bash
#SBATCH --job-name=first-sum
#SBATCH --cpus-per-task=1
#SBATCH --time=00:05:00
#SBATCH --output=sum-%j.out
#SBATCH --error=sum-%j.err

set -eu
echo "Job $SLURM_JOB_ID on $(hostname)"
echo "Sum = $((10 * 11 / 2))"
EOF
```

你会看到类似下面的两行。**记下目录和作业号**，稍后用它们找日志。看到 `Submitted` 表示队列已经接收作业。

```text
Directory: /srv/epic/ood/users/visitor/ondemand/data/sys/first-job.abc123
Submitted batch job 12345
```

为什么专门建一个目录？控制节点与计算节点各有自己的 `/home`。这次用 `--chdir` 指定两边都能访问的目录，计算节点写完小日志，你在控制节点就能读到。
{: .pg-note }

## 3. 查看结果

在控制节点终端把 `12345` 换成自己的作业号。如果重新打开过终端，将 `work` 设为刚才记下的完整路径，例如 `work=/srv/epic/ood/users/visitor/ondemand/data/sys/first-job.abc123`。

```bash
job=12345
squeue -u "$USER"
sacct -j "$job" --format=JobID,State,ExitCode,Elapsed,NodeList
```

这个作业很短，可能来不及在 `squeue` 中看到它。等 `sacct` 中主作业那行变成 `COMPLETED`、退出码为 `0:0`，再打开输出文件。

```bash
cat "$work/sum-$job.out"
```

第一行应显示作业号和你选的主机，第二行应是 `Sum = 55`。脚本退出后，Slurm 自动释放资源。

- 若作业还在 `PENDING`，先看[等待原因](03-queue.md)，无需重复提交。
- 若显示 `FAILED`，用 `cat "$work/sum-$job.err"` 查错误，再对照[作业管理与日志](job-status.md)排查。
- 想把测试换成自己的训练程序？可以[用 Job Composer 改模板](job-composer.md)或[提交已有脚本](scripts.md)。
