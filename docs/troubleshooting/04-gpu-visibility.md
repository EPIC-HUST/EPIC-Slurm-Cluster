---
layout: default
title: GPU 不可见或数量不对
parent: 运行实验时出错
grand_parent: 一般用户
nav_order: 4
---

# GPU 不可见或数量不对

在作业终端执行 `nvidia-smi -L` 查看可见设备。

## 对照 Slurm 实际分配

在控制节点用实际作业号查询 `AllocTRES`。

```bash
sacct -j 12345 --format=JobID,State,ReqTRES%100,AllocTRES%100
```

| 观察结果 | 怎么处理 |
| --- | --- |
| 已启动的作业没有 GPU 或 shard 申请 | 查看表单是否选了 **No GPU**。使用脚本时选 `--gres=gpu:1` 或 `--gres=shard:1`，二选一后重新提交。 |
| 分到 `gres/shard`，却能看到一张物理卡 | 这是共享作业的正常现象。`nvidia-smi -L` 列出设备，份额数看 `AllocTRES`。同卡作业会影响可用显存，显存不足时先减小批量，必要时申请完整 GPU。 |
| 作业能列出卡，程序仍报告没有 CUDA 设备 | 检查实际运行的 Python 环境、框架是否支持 GPU，以及脚本是否覆盖了 `CUDA_VISIBLE_DEVICES`。 |
| 已分配 GPU，作业内仍看不到卡或报驱动错误 | 保留作业号、节点、分配记录和原始报错，交给管理员。跨多个作业复现时请超级管理员核对驱动、设备登记和作业隔离。 |

### PyTorch 无法使用 GPU

在运行训练的 Python 环境执行以下命令。

```bash
python -c 'import sys, torch; print(sys.executable, torch.version.cuda, torch.cuda.is_available())'
```

先对照解释器路径。CUDA 版本显示 `None` 时，需要检查安装的 PyTorch 是否为 CUDA 版本。已有 CUDA 版本但最后显示 `False` 时，结合上面的分配记录、`nvidia-smi` 输出和程序报错继续查。
