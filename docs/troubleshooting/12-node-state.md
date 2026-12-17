---
layout: default
title: 节点处于 DOWN、DRAIN 或 INVALID_REG
parent: 故障排查
nav_order: 12
---

<a id="node-state-failure"></a>

# 节点处于 DOWN、DRAIN 或 INVALID_REG

先查节点的 `State`、`Reason` 和记录时间。业务管理员可以在控制节点执行以下只读命令，用故障节点的完整名称替换示例值。涉及主机维护、资源登记和恢复调度时，请交给超级管理员。

```bash
node=epic-cluster-compute-a100-01
scontrol show node "$node"
sinfo -N -l --nodes="$node"
squeue -w "$node"
```

| 状态或标志 | 先核实什么 |
| --- | --- |
| `DOWN` | 对照原因和时间。若为无响应，查网络、时间同步、MUNGE 和 `slurmd` 是否正常。 |
| `DRAIN`、`DRAINING` 或 `DRAINED` | 先问清是否有人安排维护，再查作业启动或清理失败。仍有作业运行时，先评估影响。 |
| `INVALID_REG` | 将实际 CPU 拓扑、内存、GPU 与 shard 登记和 `ansible/inventory/host_vars/` 对照，查明注册失败的具体字段。 |

## 网络中断的容忍与自动恢复

用 `scontrol show config` 核对现场值。仓库在 `ansible/inventory/group_vars/all/slurm.yml` 声明了以下参数。

| 参数 | 目标值 | 何时起作用 |
| --- | ---: | --- |
| `SlurmdTimeout` | 3600 | 节点持续无响应约 1 小时后，控制器可判为 DOWN |
| `MessageTimeout` | 120 | 单次往返通信的等待时间为 2 分钟 |
| `BatchStartTimeout` | 900 | 批处理作业启动的容忍时间为 15 分钟，实际检查时机由 Slurm 决定 |
| `UnkillableStepTimeout` | 1800 | 发出 SIGKILL 后仍无法清理作业步时，等待 30 分钟再触发排空 |
| `ReturnToService` | 2 | DOWN 节点重新注册且资源配置有效后可自动恢复服务 |

`UnkillableStepTimeout` 至少应为 `MessageTimeout` 的 5 倍。延长超时不能保证断网时继续投递作业，也不能保护依赖网络或共享目录的程序。`ReturnToService=2` 不会清除 `DRAIN` 标志。

## 检查与恢复

超级管理员在故障计算节点上查看同一时间段的服务和日志。若有注册错误，再用 `slurmd -C` 查看检测到的硬件配置。

```bash
systemctl status slurmd munge --no-pager
sudo journalctl -u slurmd --since today --no-pager
sudo tail -n 60 /var/log/slurm/slurmd.log
```

回到控制节点，对照 `/var/log/slurm/slurmctld.log` 确认注册结果。若该节点在用户部署中曾被延后，先[恢复同步并补齐账户、SSH 和配额](../admin/users.md#离线节点的延后与恢复)。

仅在故障已修复、维护已结束、资源登记正确且仍需手动恢复时，由超级管理员在控制节点确认 `$node` 是刚检查的目标，再执行 `scontrol update NodeName="$node" State=RESUME`。随后重新查看 `scontrol show node "$node"`，用一个短作业确认能启动并退出。

不要批量清除排空标志。反复注册失败时保留原因和日志，不要删除节点定义、重建文件系统或清空 Slurm 状态。
{: .pg-warn }
