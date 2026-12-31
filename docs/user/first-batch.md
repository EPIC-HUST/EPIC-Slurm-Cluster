---
layout: default
title: 第一个批处理作业
parent: 快速入门
grand_parent: 一般用户
nav_order: 2
---

# 第一个批处理作业

在计算节点上求 1 到 10 的和，结果写入共享目录。

## 1. 找一台能提交作业的主机

[登录 OOD](01-quick-start.md#1-打开-ood)。在首页 **Node Status** 的 **Access** 栏找一台标有 **Slurm** 的主机。将鼠标停在 **Node** 列的简称上，查看完整主机名。比如 `RTX4070-01` 对应 `epic-cluster-compute-rtx4070-01`。

## 2. 把作业交给 Slurm

打开[控制节点终端](07-cmd-access.md)，将 `partition` 换成选中的完整主机名，执行以下命令。

```bash
partition=epic-cluster-compute-rtx4070-01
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
echo "Sum = $((10 * 11 / 2))"
EOF
```

你会看到类似下面的两行。**记下目录和作业号**，稍后用它们找日志。看到 `Submitted` 表示队列已经接收作业。

```text
Directory: /srv/epic/ood/users/visitor/ondemand/data/sys/first-job.abc123
Submitted batch job 12345
```

## 3. 查看结果

作业结束后，在同一终端把 `12345` 换成作业号。

```bash
job=12345
cat "$work/sum-$job.out"
```

输出应为 `Sum = 55`。
