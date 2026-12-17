---
layout: default
title: Job Composer 批处理
parent: 用户指南
nav_order: 4
---

# Job Composer 批处理

想把训练留给集群，明天再回来查结果？在 Job Composer 里选一个接近需求的模板，先用小样本跑通，再调整时限和资源。

<a id="create"></a>

## 从模板创建作业

1. 在 OOD 打开 **Job Composer → New Job → From Template**。
2. 训练选 **GPU training job**，多组参数并行试验选 **Parameter sweep array job**。另有 **epymarl_based_training**，只适用于已准备好对应项目、环境和启动脚本的实验。
3. 取一个能认出实验的名称，点 **Create New Job**。这一步只创建私人副本。打开目录里的 `job.sh`，先改脚本，最后才点 **Submit**。

目录里的 `manifest.yml` 记录模板名称和脚本入口。建议只放脚本和小参数文件，尽量控制在 65 KB 以内。数据集、环境、模型权重和大量输出请放在目标节点的[工作空间](05-storage.md)。

<a id="paths"></a>

## 先分清两个目录

- **提交目录**存放 `job.sh` 和小配置，脚本可用 `$SLURM_SUBMIT_DIR` 引用它。模板的 `--output` 与 `--error` 使用相对文件名，默认在作业工作目录生成日志。
- **实验目录**存放训练代码和模型。脚本运行后用 `cd` 进入它。先在目标节点的 [Shell](interactive-apps.md) 中执行 `pwd`、`ls`，确认有训练脚本、数据和可用环境。

Slurm 会在执行脚本之前打开日志。若改成 `--output=logs/%x-%j.out`，提交前就要在作业工作目录创建 `logs`。把 `mkdir -p logs` 写到脚本里已经来不及了。
{: .pg-warn }

<a id="gpu"></a>

## 改一份 GPU 训练模板

先检查 `job.sh` 开头的 `#SBATCH` 行。单个 `#` 让 Slurm 读取指令，模板中的 `##SBATCH` 行处于停用状态。

| 要检查的参数 | 怎么改 |
| --- | --- |
| `--partition` | 改成已获授权、放有代码和数据的完整节点名，如 `epic-cluster-compute-rtx4070-01`。 |
| `--cpus-per-task`、`--mem` | 按实际并行度和内存峰值调整，别直接沿用模板的 8 核、32 GB。 |
| `--gres` | 模板申请一张整卡。要用共享 GPU，停用 `gpu:1` 那行并启用 `shard:1`。多卡需求请先核对[节点规格](04-shared-resources.md)。 |
| `--time` | 第一次可用 `00:10:00` 做小测试。批处理时限最多 14 天。 |
| `--output`、`--error` | 保留 `%x-%j.out` 和 `%x-%j.err`，让每个作业单独记日志。 |

**模板默认会激活示例环境并运行 `nvidia-smi`。** 看见显卡信息只说明检测命令执行了。正式训练还要把环境和实际启动命令换成自己的。

例如，假设你在目标节点上准备了一个带 `train.py` 的目录和一个 Python 虚拟环境。保留模板的资源指令，把执行部分换成以下内容，并改成自己的实际路径。

```bash
set -euo pipefail
cd "/workspace/runs/EPIC-RL/$USER/demo"
source "/workspace/envs/EPIC-RL/$USER/demo/bin/activate"
echo "Job $SLURM_JOB_ID on $(hostname) in $PWD"
nvidia-smi -L
srun python train.py
```

<a id="array"></a>

## 一行参数跑一次实验

打开 **Parameter sweep array job**。默认 `parameters.txt` 有 4 行，`#SBATCH --array=1-4%2` 表示一共 4 个子任务，同时最多运行 2 个。保留模板的示例输出命令，先验证每个下标读到的参数是否正确。

```text
--learning-rate 1e-3 --batch-size 32
--learning-rate 3e-4 --batch-size 32
--learning-rate 1e-4 --batch-size 64
--learning-rate 3e-5 --batch-size 64
```

脚本用 `SLURM_ARRAY_TASK_ID` 选行，再按空白拆成 `EXTRA_ARGS`。参数行避免空行和带空格的单个值。增删行后同步修改 `--array` 的范围。正式运行时，先激活所需环境，再将打印参数的示例命令换为实际程序，例如下面这段。

```bash
run="/workspace/runs/EPIC-RL/$USER/demo"
out="$run/${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
mkdir -p "$out"
cd "$out"
python "$run/train.py" "${EXTRA_ARGS[@]}"
```

默认每个子任务申请 2 个 CPU 核，GPU 申请行都已注释。若给每个任务申请 1 张整卡，并发 2 个就需要 2 张卡。只有 1 张卡的节点上可以把并发改成 `%1`。

## 提交后先检查一份日志

保存 `job.sh` 并点 **Submit**，记下作业号。普通模板的日志类似 `gpu-train-12345.out`，数组第 2 个子任务的日志类似 `parameter-sweep-12345-2.out`。分别检查同名 `.err`、实际启动命令和实验输出，再决定是否扩大规模。详见[作业管理与日志](job-status.md)。
