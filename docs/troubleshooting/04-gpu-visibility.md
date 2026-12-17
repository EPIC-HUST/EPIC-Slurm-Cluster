---
layout: default
title: GPU 不可见或数量不对
parent: 故障排查
nav_order: 4
---

# GPU 不可见或数量不对

先确认命令运行在哪里。控制节点终端用来提交作业。A100 的普通 SSH 和 VS Code Remote 登录会话也受[设备访问策略](../developer/09-a100-node-baseline.md#ssh-登录会话与-gpu)限制。请在已申请 GPU 的计算作业或交互会话里执行以下命令。

```bash
hostname
echo "Job: ${SLURM_JOB_ID:-unset}"
echo "CUDA_VISIBLE_DEVICES: ${CUDA_VISIBLE_DEVICES:-unset}"
nvidia-smi -L
```

如果没有作业号，先从 OOD 申请 GPU，或运行[五分钟测试脚本](../user/04-shared-resources.md#在-slurm-脚本中申请)。测试只需 Slurm 提交权限。

## 对照 Slurm 实际分配

在控制节点用实际作业号替换 `12345`。作业仍在运行时也可以用 `scontrol show job 12345` 查详情。

```bash
sacct -j 12345 --format=JobID,State,ReqTRES%100,AllocTRES%100
```

| 观察结果 | 怎么处理 |
| --- | --- |
| 已启动的作业没有 GPU 或 shard 申请 | 查看表单是否选了 **No GPU**。使用脚本时选 `--gres=gpu:1` 或 `--gres=shard:1`，二选一后重新提交。 |
| 分到 `gres/shard`，却能看到一张物理卡 | 这是共享作业的正常现象。`nvidia-smi -L` 列出设备，份额数看 `AllocTRES`。同卡作业会影响可用显存，显存不足时先减小批量，必要时申请完整 GPU。 |
| 作业能列出卡，程序仍报告没有 CUDA 设备 | 检查实际运行的 Python 环境、框架是否支持 GPU，以及脚本是否覆盖了 `CUDA_VISIBLE_DEVICES`。 |
| 已分配 GPU，作业内仍看不到卡或报驱动错误 | 保留作业号、节点、分配记录和原始报错，交给管理员。跨多个作业复现时请超级管理员核对驱动、设备登记和作业隔离。 |

请不要自行改设备权限。超级管理员可按 [A100 节点基线](../developer/09-a100-node-baseline.md)分别验证登录会话、Slurm 作业和维护会话的可见范围。
