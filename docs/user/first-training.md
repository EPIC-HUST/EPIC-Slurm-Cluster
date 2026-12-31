---
layout: default
title: 第一次 GPU 训练
parent: 快速入门
grand_parent: 一般用户
nav_order: 3
---

# 第一次 GPU 训练

用 GPU 拟合 `y = 2x + 1`，将学到的斜率和截距保存为 `metrics.csv`。

## 1. 在本机准备训练文件

将下面的代码保存为 `train.py`。

```python
import csv
import os
from pathlib import Path

import torch

job = os.environ["SLURM_JOB_ID"]
x = torch.arange(-2, 3, device="cuda", dtype=torch.float32)
y = 2 * x + 1
w = torch.zeros((), device="cuda", requires_grad=True)
b = torch.zeros((), device="cuda", requires_grad=True)
for step in range(60):
    loss = ((w * x + b - y) ** 2).mean()
    if step % 20 == 0:
        print("step", step, "loss", loss.item())
    loss.backward()
    with torch.no_grad():
        for p in (w, b):
            p -= 0.1 * p.grad
            p.grad = None

out = Path("results") / job
out.mkdir(parents=True)
with (out / "metrics.csv").open("w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["job", "slope", "intercept"])
    writer.writerow([job, round(w.item(), 4), round(b.item(), 4)])
print("Saved", out / "metrics.csv")
```

在 OOD **Files** 的控制节点个人主目录下创建 `epic-fit`，打开目录并点 **Upload** 上传 `train.py`。

## 2. 在计算节点准备 Python

从 [OOD 首页](dashboard.md) 选一台 **Access** 带 **Slurm** 的主机，记下完整主机名。打开 [Interactive Apps → Shell](interactive-apps.md)，选这台主机、1 个 CPU 核、**No GPU** 和 1 小时。准备环境时暂时不用显卡。

已有 GPU 版 PyTorch 环境时，直接在第 3 步填写该环境的 Python 路径。新建环境时在计算节点 Shell 中执行以下命令。

```bash
envdir="$HOME/.venvs/epic-fit"
python3 -m venv "$envdir" && source "$envdir/bin/activate"
```

在 [PyTorch 安装页](https://pytorch.org/get-started/locally/)选择 Linux、Pip、Python 和对应的 CUDA 版本，运行生成的安装命令。

```bash
python -c 'import sys, torch; print(sys.executable, torch.__version__, torch.version.cuda)'
```

输出应包含 Python 的绝对路径和 CUDA 版本号。记下路径并[结束 Shell 会话](01-quick-start.md#3-查看任务)。

## 3. 在控制节点提交

打开[控制节点终端](07-cmd-access.md)，将 `partition` 和 `py` 换成上一步的主机名和 Python 路径。脚本申请一份共享 GPU。

```bash
partition=epic-cluster-compute-rtx4070-01
py="/home/$USER/.venvs/epic-fit/bin/python"
shared="/srv/epic/ood/users/$USER/ondemand/data/sys"
work=$(mktemp -d "$shared/fit.XXXXXX") &&
cp "$HOME/epic-fit/train.py" "$work/train.py" &&
printf 'Directory: %s\n' "$work" &&
sbatch --partition="$partition" --chdir="$work" --export=ALL,TRAIN_PY="$py" <<'BATCH'
#!/usr/bin/env bash
#SBATCH --job-name=epic-fit
#SBATCH --cpus-per-task=1
#SBATCH --gres=shard:1
#SBATCH --time=00:10:00
#SBATCH --output=fit-%j.out
#SBATCH --error=fit-%j.err
set -eu
exec "$TRAIN_PY" -u train.py
BATCH
```

终端会打印实验目录和作业号。

## 4. 查看训练结果

作业结束后，在同一终端把 `12345` 换成作业号。

```bash
job=12345
cat "$work/fit-$job.out"
cat "$work/results/$job/metrics.csv"
```

日志中的 `loss` 应逐步下降，CSV 中的 `slope` 和 `intercept` 应分别接近 `2` 和 `1`。

<a id="download"></a>

## 5. 下载到自己的电脑

在控制节点把小结果复制回刚才上传文件的目录，文件名带上作业号。

```bash
cp "$work/results/$job/metrics.csv" "$HOME/epic-fit/metrics-$job.csv"
```

回到 **Files**，刷新控制节点个人主目录下的 `epic-fit`，选中 `metrics-作业号.csv`，点 **Download**。在本机打开文件，对照上一步的作业号、斜率和截距。无需登录计算节点。

<a id="own-project"></a>

## 换成自己的项目

- 上传自己的代码和小配置，把第 3 步的 `cp` 和 `exec` 换成相应文件与启动命令。若代码已经在目标节点上，先用 `output_dir="$PWD/results/$SLURM_JOB_ID"` 和 `mkdir -p "$output_dir"` 准备共享结果目录，再 `cd` 到项目目录，让训练程序把少量指标写到 `"$output_dir"`。
- 数据集、模型和大批量输出留在[目标节点已确认可用的磁盘](05-storage.md#推荐目录)。有 SSH 权限时可用 [scp 或 rsync](06-ssh-connect.md#transfer)。只有 Slurm 权限且要搬运大文件时，先和管理员确认该节点的数据传输方式。
