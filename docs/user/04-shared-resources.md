---
layout: default
title: GPU 共享与 CPU 分配
parent: 一般用户
nav_order: 10
---

# GPU 共享与 CPU 分配

<img class="peppa-float" src="{{ '/assets/img/peppa-developer.png' | relative_url }}" alt="乔治">

<a id="什么时候使用"></a>

## 选择建议

| 你要做的事 | OOD 表单 | Slurm 脚本 |
| --- | --- | --- |
| 只用 CPU 处理数据 | No GPU | 省略 GPU 申请行 |
| 调试、小模型推理、用 GPU 做少量预处理 | Shared GPU，先试最小份额 | `#SBATCH --gres=shard:1` |
| 长时间训练、需要大显存或稳定吞吐 | 1 full GPU | `#SBATCH --gres=gpu:1` |
| 在 A100 节点上运行双卡训练 | 2 full GPUs | `#SBATCH --gres=gpu:2` |

## Shared GPU

<a id="什么是shared-gpu"></a>

Slurm 把一张物理 GPU 分成若干个调度份额，每份叫一个 **shard**。同样申请 `shard:1`，在 A100 上占四份中的一份，在 RTX 4070 上占两份中的一份。

### 可用规格

| 分区 | 每张卡的份额数 | OOD 的 Shared GPU 选项 | 脚本中对应的申请值 |
| --- | ---: | --- | --- |
| A100 | 4 | 1/4、2/4、3/4 | `shard:1`、`shard:2`、`shard:3` |
| RTX 4070 | 2 | 1/2 | `shard:1` |

要用多张完整 GPU，请选 A100 节点。当前每台 RTX 4070 节点只有一张卡。

**份额能保证多少显存？** Slurm 不会把同一份 shard 分给两个作业，但其他作业可以用这张卡上的剩余份额。选择 **Shared GPU (1/4)** 并不保证能用到四分之一的显存或算力。可用显存和计算速度都会随同卡作业变化。申请完整 GPU 后，Slurm 会把整张卡留给你的作业，不再分出 shard。
{: .pg-note }

### 在 OOD 中申请

以在 A100 上调试为例，打开 JupyterLab、Code Server、Shell 或 Script 的提交表单。

1. 在 **Target host** 中选择有权使用的 A100 节点。切换节点后，表单会更新可选的 GPU 规格。
2. 在 **GPU resource** 中选 **Shared GPU (1/4)**，在 **CPU cores** 中填 `2`。Script 的这两项叫 **GPU resource per task** 和 **CPU cores per task**，填的是每个任务的用量。
3. 填好时长等其余参数后提交。表单会生成 GPU 申请参数，请勿在 **Additional sbatch arguments** 里重复填写 `--gres`、`--gpus` 或 `-G`。

### 在 Slurm 脚本中申请

把以下脚本保存为控制节点上的 `~/gpu-check.sh`，本例申请 2 核和 1 份 A100。

```bash
#!/usr/bin/env bash
#SBATCH --partition=epic-cluster-compute-a100-01
#SBATCH --cpus-per-task=2
#SBATCH --gres=shard:1
#SBATCH --time=00:05:00
#SBATCH --output=gpu-check-%j.out

echo "CPU cores per task: $SLURM_CPUS_PER_TASK"
nvidia-smi -L
```

要换成完整 GPU，把 `#SBATCH --gres=shard:1` 改为 `#SBATCH --gres=gpu:1`。同一个作业只能选一种。要在 RTX 4070 上试跑，请把分区改成已获授权的节点名，例如 `epic-cluster-compute-rtx4070-01`。

在[控制节点终端](07-cmd-access.md)提交，日志写入 OOD 共享目录。

```bash
work="/srv/epic/ood/users/$USER/ondemand/data/sys/gpu-check"
mkdir -p "$work" && sbatch --chdir="$work" "$HOME/gpu-check.sh"
```

### 检查分配结果

记下 `sbatch` 返回的作业号。等作业结束后，在控制节点终端查看共享目录中的日志和 Slurm 记录。请把下面的 `12345` 换成自己的作业号。

```bash
job=12345
cat "/srv/epic/ood/users/$USER/ondemand/data/sys/gpu-check/gpu-check-$job.out"
sacct -j "$job" --format=JobID,State,Elapsed,AllocTRES%80
```

日志应列出 CPU 核数和物理卡。`AllocTRES` 里的 `gres/shard` 表示共享份额，`gres/gpu` 表示整卡。

## CPU 分配

所有分区都关闭了 CPU 超分。同一计算节点可以同时运行多个 Slurm 作业，每个 CPU 核同一时间只分给一个作业。即使两个作业共享 GPU，它们也各用各的 CPU 核。这条规则只适用于 Slurm 作业，普通 SSH 进程仍可能影响整机性能。

OOD 表单没有 CPU 超分开关，按程序实际能用上的并行度填写 **CPU cores** 即可。使用脚本时，如果每个任务需要 4 个 CPU 核，加上这一行。

```bash
#SBATCH --cpus-per-task=4
```

旧脚本请删除 `#SBATCH --oversubscribe`。当前控制器上，默认的作业属性 `OverSubscribe=OK` 仍受分区策略约束。用 `scontrol update` 把作业改成 `OverSubscribe=NO` 会额外要求整个节点空闲，可能让你等得更久。修改脚本只影响下一次提交。
{: .pg-warn }

[GPU 分配与可见性排查](../troubleshooting/04-gpu-visibility.md)
