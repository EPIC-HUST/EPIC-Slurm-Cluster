---
layout: default
title: 作业或分区异常
parent: 故障排查
nav_order: 7
---

# 作业或分区异常

先确认受影响的是一个用户、一个分区，还是多个用户和分区。业务管理员可在控制节点按下面的顺序定位。把 `visitor` 和 `12345` 换成实际用户名和作业号。

## 提交时就报错

还没有作业号时，请用户提供提交入口、报错原文及申请的分区、记账账户和 QoS。在 OOD「用户目录」查看有效期与目标节点上的「Slurm 提交」，再到「待部署」确认授权已发布。

```bash
sudo epic-user show visitor
sudo epic-user plan
sinfo -N -l
```

集群按完整节点名划分分区，没有默认分区。手写脚本请核对 `--partition`。有 SSH 权限或加入某个 Linux 组，都不能代替分区授权。若授权正确却被拒绝，继续查[账户与分区关联](13-association-enforcement.md)。

## 已经取得作业号

在队列中时看 `scontrol`，已离开队列时查 `sacct`。主作业行和作业步可能有不同的退出码。

```bash
scontrol show job 12345
sacct -j 12345 --format=JobID%24,User,Account,Partition%40,State,ExitCode,Elapsed,AllocTRES%100
```

| 观察结果 | 下一步 |
| --- | --- |
| 只有这份作业在等待 | 根据 `Reason` 核对申请规模、优先级和限额，见[作业一直排队](01-job-pending.md)。 |
| 只有这份作业退出异常 | 按[失败日志](02-job-failed.md)或[瞬间完成](17-job-finishes-immediately.md)检查脚本。 |
| 同一节点上的多份作业都无法启动 | 查 `scontrol show node` 的状态和原因，出现 `DOWN`、`DRAIN` 或 `INVALID_REG` 时交给超级管理员[检查节点](12-node-state.md)。 |
| 多个账户的记账查询一起报连接错误 | 保留报错和时间，交给超级管理员检查 [SlurmDBD](09-slurmdbd.md)。 |

重排、取消或调整作业前，先确认用户的原始请求及重复运行的后果，见[作业管理](../admin/jobs.md)。
