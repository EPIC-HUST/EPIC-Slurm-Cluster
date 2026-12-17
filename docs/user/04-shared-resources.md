---
layout: default
title: GPU 共享与 CPU 分配
parent: 用户指南
nav_order: 9
---

# GPU 共享与 CPU 分配

<img class="peppa-float" src="{{ '/assets/img/peppa-developer.png' | relative_url }}" alt="乔治">

只想跑几步，看看模型能不能正常推理？可以先申请一份 **Shared GPU** 和 1–2 个 CPU 核。要跑一整晚的训练，或是比较两版代码的速度，建议申请完整 GPU。程序只用 CPU 时，记得选 **No GPU**。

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

下面这个短作业申请一份 A100 和两个 CPU 核，只打印作业信息，最多运行五分钟。你只需要目标节点的 Slurm 提交权限，全程无需 SSH 直连计算节点。

把下面的脚本保存为 `gpu-check.sh`，用 OOD 文件管理器上传到控制节点的个人主目录（`$HOME`）。也可以直接在[控制节点终端](07-cmd-access.md)里用编辑器创建 `~/gpu-check.sh`。

```bash
#!/usr/bin/env bash
#SBATCH --partition=epic-cluster-compute-a100-01
#SBATCH --cpus-per-task=2
#SBATCH --gres=shard:1
#SBATCH --time=00:05:00
#SBATCH --output=gpu-check-%j.out

echo "Job $SLURM_JOB_ID on $(hostname)"
echo "CPU cores per task: $SLURM_CPUS_PER_TASK"
nvidia-smi -L
```

要换成完整 GPU，把 `#SBATCH --gres=shard:1` 改为 `#SBATCH --gres=gpu:1`。同一个作业只能选一种。要在 RTX 4070 上试跑，请把分区改成已获授权的节点名，例如 `epic-cluster-compute-rtx4070-01`。

控制节点和计算节点各有自己的 `/home`。Slurm 会把提交的脚本送到计算节点执行，但不会自动把日志带回控制节点。所以这次在个人的 [OOD 共享目录](05-storage.md#ood-files)下建一个小目录，用 `--chdir` 指定它作为作业的工作目录。请在控制节点终端运行以下命令。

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

日志会显示运行节点、每个任务的 CPU 核数和作业内可见的 GPU。即使只申请一份 shard，`nvidia-smi -L` 也会列出物理卡。要分清共享还是独占，请看作业记录的 `AllocTRES`，核对分到的是 `gres/shard` 还是 `gres/gpu`。

接着用实际程序跑一小批数据，看看显存峰值、耗时和吞吐量。遇到显存不足时，可以先减小批量（batch size）。如果每次测速的结果相差很大，或程序需要大量显存，改用完整 GPU 再测一次。

## CPU 分配

所有分区都关闭了 CPU 超分。同一计算节点可以同时运行多个 Slurm 作业，每个 CPU 核同一时间只分给一个作业。即使两个作业共享 GPU，它们也各用各的 CPU 核。这条规则只适用于 Slurm 作业，普通 SSH 进程仍可能影响整机性能。

OOD 表单没有 CPU 超分开关，按程序实际能用上的并行度填写 **CPU cores** 即可。使用脚本时，如果每个任务需要 4 个 CPU 核，加上这一行。

```bash
#SBATCH --cpus-per-task=4
```

旧脚本请删除 `#SBATCH --oversubscribe`。当前控制器上，默认的作业属性 `OverSubscribe=OK` 仍受分区策略约束。用 `scontrol update` 把作业改成 `OverSubscribe=NO` 会额外要求整个节点空闲，可能让你等得更久。修改脚本只影响下一次提交。
{: .pg-warn }

## 遇到问题时

| 现象 | 先检查什么 |
| --- | --- |
| **Target host** 里找不到目标节点 | 表单只列出已获 Slurm 授权的节点。请管理员核对该节点的提交权限。 |
| 表单提示 `Set GPU resources with the GPU resource field.` | 删除附加参数里的 GPU 选项，回到表单重新选择 GPU。 |
| 作业一直处于 `PENDING` | 用 `squeue -u "$USER"` 查看等待原因。即使有空闲 GPU，也可能还缺 CPU 核。详见[排队与优先级](03-queue.md)。 |
| 作业里看不到 GPU | 核对是否选了 **No GPU**，再检查 `AllocTRES`。请在计算作业里运行 `nvidia-smi -L`，控制节点终端看不到作业分到的卡。 |
