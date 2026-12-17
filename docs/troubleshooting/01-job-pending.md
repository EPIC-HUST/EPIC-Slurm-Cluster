---
layout: default
title: 作业一直排队
parent: 故障排查
nav_order: 1
---

# 作业一直排队

`PD` 是 `PENDING` 的缩写。先看 Slurm 给出的等待原因，再决定要不要改申请。重复提交相同任务可能让它们稍后一起启动。

在[控制节点终端](../user/07-cmd-access.md)列出自己的作业，再把 `12345` 换成正在排队的作业号。

```bash
squeue -u "$USER" -o "%.18i %32P %12T %R"
scontrol show job 12345
```

## 根据 Reason 判断

| 看到的原因 | 下一步 |
| --- | --- |
| `Priority` | 有优先级更高的作业。用 `sprio -j 12345` 看优先级组成，保留当前作业继续等。 |
| `Resources` | 目标分区暂时凑不齐所需资源。核对 CPU 核数、GPU 或 shard 数、内存和时限。即使能看到空闲 GPU，也可能缺少其他资源。 |
| `ReqNodeNotAvail` | 查看 `sinfo -N -l` 中目标节点的状态。如处于维护、排空或离线状态，请向管理员确认可用时间。 |
| 原因包含 `QOS`、`Assoc` 或 `Limit` | 记录完整原因，请管理员核对账户、QoS 和实际触发的限额。单看这个词无法判断是哪一项。 |

等待原因可能随调度变化。若申请明显过大，先估算实际用量，再决定是否取消原作业、修改脚本并重新提交。改动本地脚本不会更新已有作业。需要小规模调试时可以试试[共享 GPU](../user/04-shared-resources.md)。

如果作业已经离开队列，请用 `sacct -j 12345 --format=JobID,State,Elapsed,ExitCode` 确认结果。若一直无法排到，请把作业号、目标分区、`Reason` 和申请参数交给管理员[检查作业或分区](07-job-partition.md)。
