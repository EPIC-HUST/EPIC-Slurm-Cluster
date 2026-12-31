---
layout: default
title: 作业一直排队
parent: 运行实验时出错
grand_parent: 一般用户
nav_order: 1
---

# 作业一直排队

在[控制节点终端](../user/07-cmd-access.md)查看作业的 `Reason`。将 `12345` 换成作业号。

```bash
scontrol show job 12345
```

## 根据 Reason 判断

| 看到的原因 | 下一步 |
| --- | --- |
| `Priority` | 有优先级更高的作业。用 `sprio -j 12345` 看优先级组成，保留当前作业继续等。 |
| `Resources` | 目标分区暂时凑不齐所需资源。先核对 CPU 核数、整卡或共享份额数，再看时限能否放进调度空档。当前分区不按剩余申报内存排队，不要仅为了提前启动而调低 `--mem`。 |
| `ReqNodeNotAvail` | 查看 `sinfo -N -l` 中目标节点的状态。如处于维护、排空或离线状态，请向管理员确认可用时间。 |
| 原因包含 `QOS`、`Assoc` 或 `Limit` | 记录完整原因，请管理员核对账户、QoS 和实际触发的限额。单看这个词无法判断是哪一项。 |

作业获分配后，状态会从 `PENDING` 变为 `RUNNING`。
