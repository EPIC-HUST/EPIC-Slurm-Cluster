---
layout: default
title: 提交已有脚本
parent: 用户指南
nav_order: 6
---

# 提交已有脚本

先看文件放在哪里，以及由谁决定资源。脚本里已经写了 `#SBATCH`，从控制节点运行 `sbatch` 最直接。已有一个计算节点上的 Bash 文件，想从网页选主机和并发数，就用 **Script**。只想临时测试几条命令，可以用 `srun`。

<a id="sbatch"></a>

## 在控制节点用 sbatch 提交

把 `train.slurm` 上传到控制节点主目录。先看脚本开头的 `#SBATCH`，核对分区、核数、GPU、时限和输出路径。任务要读的程序、环境和数据必须在目标节点上可用。Slurm 会传递提交脚本，旁边的文件不会自动跟过去。

例如，假设脚本会用绝对路径访问数据，想把小日志留在控制节点能读到的目录，在[控制节点终端](07-cmd-access.md)运行下面的命令。把示例分区替换为自己的授权分区。

```bash
work="/srv/epic/ood/users/$USER/ondemand/data/sys/batch-logs"
mkdir -p "$work" &&
sbatch --partition=epic-cluster-compute-rtx4070-01 \
  --chdir="$work" --output='train-%j.out' --error='train-%j.err' \
  "$HOME/train.slurm"
```

命令行里的同名选项优先于脚本头部的指令。脚本以 `$work` 为初始工作目录，若它依赖相对路径，请在执行程序前用 `cd` 进入实际项目目录。记下返回的作业号，[按编号查看结果](job-status.md#logs)。

<a id="script"></a>

## 用 Script 运行计算节点上的 Bash 文件

**Script** 由表单生成 Slurm 作业，再用 `/bin/bash` 调用你指定的文件。脚本内的 `#SBATCH` 行在这个入口下只是 Bash 注释。资源和数组范围请填在表单里。
{: .pg-note }

假设已有 4 组参数，想一次并行试 2 组。先在目标节点上准备一个可读的 `test.sh` 文件和已有的可写目录。没有 SSH 权限也可以用该节点的 [Shell](interactive-apps.md) 创建文件。

```bash
#!/usr/bin/env bash
set -eu
job=${1#--JobID=}
index=${2#--ID=}
host=${3#--host=}
work=${4#--workdir=}
cd "$work"
printf 'Job %s, case %s on %s\n' "$job" "$index" "$host" > "case-$job-$index.txt"
```

打开 **Interactive Apps → Script**，按下面的设置试跑。

| 表单字段 | 怎么填 |
| --- | --- |
| **Target host**、**Account** | 选放有 `test.sh` 的授权节点及记账账户。 |
| **Script path on the target host** | 填完整文件名，如 `/home/visitor/test.sh`。把 `visitor` 换成自己的用户名。 |
| **Working directory on the target host** | 填已有目录，例如 `/home/visitor`。用不含空格或 Shell 特殊字符的绝对路径。 |
| **Job array indexes** | 填 `1-4%2`。只跑一次就填 `1`。 |
| **CPU cores per task**、**Memory per task (GB)** | 每个子任务分别填 `1` 和 `2`。 |
| **GPU resource per task** | 选 **No GPU**。需要 GPU 时，按每个子任务选[完整卡或共享份额](04-shared-resources.md)。 |
| **Runtime** | 这次填 `1` 小时。Script 的上限是 336 小时（14 天）。 |
| **Additional sbatch arguments** | 留空。 |

作业启动后，表单会依次传入 `--JobID=…`、`--ID=…`、`--host=…` 和 `--workdir=…`。工作目录只作为参数传入，脚本要自己执行 `cd`。等四个子任务都结束，到目标目录找四份 `case-作业号-下标.txt`，再把 `printf` 那一行替换成自己的命令。

<a id="srun"></a>

## 用 srun 临时打开计算节点终端

在控制节点上运行以下命令，先换成你有权限的分区。作业需要排队。拿到提示符后，执行 `hostname` 和 `echo "$SLURM_JOB_ID"` 确认节点和作业号。

```bash
srun --partition=epic-cluster-compute-rtx4070-01 \
  --cpus-per-task=1 --time=00:10:00 --pty bash
```

这个示例不申请显卡。需要调试 CUDA 时，在 `--pty bash` 前加 `--gres=shard:1` 或 `--gres=gpu:1`，二选一。完成后输入 `exit` 退出本次分配，回到控制节点用 `squeue -u "$USER"` 确认释放。
