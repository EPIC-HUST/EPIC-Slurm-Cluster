---
layout: default
title: Job Composer 批处理
parent: 一般用户
nav_order: 5
---

# Job Composer 批处理

在 OOD 里用模板提交单次训练或一组参数实验。

<a id="create"></a>

## 从模板创建作业

1. 在 OOD 打开 **Job Composer → New Job → From Template**。
2. 训练选 **GPU training job**，多组参数并行试验选 **Parameter sweep array job**。另有 **epymarl_based_training**，只适用于已准备好对应项目、环境和启动脚本的实验。
3. 取一个能认出实验的名称，点 **Create New Job**。这一步只创建私人副本。打开目录里的 `job.sh`，先改脚本，最后才点 **Submit**。

<a id="paths"></a>

## 先分清两个目录

- **提交目录**存放 `job.sh` 和小配置，脚本可用 `$SLURM_SUBMIT_DIR` 引用它。模板的 `--output` 与 `--error` 使用相对文件名，默认在作业工作目录生成日志。
- **实验目录**存放训练代码和模型。脚本运行后用 `cd` 进入它。

Slurm 会在执行脚本之前打开日志。若改成 `--output=logs/%x-%j.out`，提交前就要在作业工作目录创建 `logs`。把 `mkdir -p logs` 写到脚本里已经来不及了。
{: .pg-warn }

<a id="gpu"></a>

## 改一份 GPU 训练模板

在 `job.sh` 中设置资源。

| 参数 | 怎么改 |
| --- | --- |
| `--partition` | 改成已获授权、放有代码和数据的完整节点名，如 `epic-cluster-compute-rtx4070-01`。 |
| `--cpus-per-task`、`--mem` | 按实际并行度和预计内存峰值填写。当前模板启用了 8 核、32 GB。模板注释中“配置此参数会导致任务无法开始运行”与当前分区配置不符。内存申报用于显示和记账，不能保证独占这些内存。 |
| `--gres` | 模板申请一张整卡。要用共享 GPU，停用 `gpu:1` 那行并启用 `shard:1`。多卡需求请先核对[节点规格](04-shared-resources.md)。 |
| `--time` | 第一次可用 `00:10:00` 做小测试。批处理时限最多 14 天。 |
| `--output`、`--error` | 保留 `%x-%j.out` 和 `%x-%j.err`，让每个作业单独记日志。 |

以下示例在计算节点的 `~/epic-fit` 运行训练。保留模板里的资源指令，将执行部分替换为以下内容。

```bash
set -euo pipefail
cd "$HOME/epic-fit"
py="$HOME/.venvs/epic-fit/bin/python"

srun "$py" -u train.py
```

若使用[存储页中创建的 conda 环境](05-storage.md#conda)，把 `py=...` 一行换成那里的初始化和激活命令，随后设 `py="$(command -v python)"`。核对日志中的解释器路径后再扩大规模。

<a id="array"></a>

## 一行参数跑一次实验

打开 **Parameter sweep array job**。把默认的 A100 分区换成代码所在且已授权的分区。默认 `parameters.txt` 有 4 行，`#SBATCH --array=1-4%2` 表示一共 4 个子任务，同时最多运行 2 个。保留模板的示例输出命令，先验证每个下标读到的参数是否正确。

```text
--learning-rate 1e-3 --batch-size 32
--learning-rate 3e-4 --batch-size 32
--learning-rate 1e-4 --batch-size 64
--learning-rate 3e-5 --batch-size 64
```

脚本用 `SLURM_ARRAY_TASK_ID` 选行，再按空白拆成 `EXTRA_ARGS`。参数行避免空行和带空格的单个值。增删行后同步修改 `--array` 的范围。正式运行时，先激活所需环境，再将打印参数的示例命令换为实际程序，例如下面这段。

```bash
run="$HOME/epic-fit"
out="$run/${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
mkdir -p "$out"
cd "$out"
python "$run/train.py" "${EXTRA_ARGS[@]}"
```

默认每个子任务申请 2 个 CPU 核，GPU 申请行都已注释。若给每个任务申请 1 张整卡，并发 2 个就需要 2 张卡。只有 1 张卡的节点上可以把并发改成 `%1`。

## 提交作业

保存 `job.sh`，点 **Submit**。按返回的作业号打开[日志](job-status.md#logs)。例如普通作业的 `gpu-train-12345.out` 或数组任务的 `parameter-sweep-12345-2.out`。
