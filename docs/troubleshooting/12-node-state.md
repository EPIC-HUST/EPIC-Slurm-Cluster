---
layout: default
title: 节点处于 DOWN、DRAIN 或 INVALID_REG
parent: 故障排查
grand_parent: 超级管理员
nav_order: 12
---

<a id="node-state-failure"></a>

# 节点处于 DOWN、DRAIN 或 INVALID_REG

在控制节点查询目标节点的 `State` 和 `Reason`。将示例主机名换成实际节点名。

```bash
scontrol show node epic-cluster-compute-3090-01
scontrol show partition epic-cluster-compute-3090-01
```

| 状态或标志 | 先核实什么 |
| --- | --- |
| `DOWN` | 对照原因和时间。若为无响应，查网络、时间同步、MUNGE 和 `slurmd` 是否正常。 |
| `DRAIN`、`DRAINING` 或 `DRAINED` | 先问清是否有人安排维护，再查作业启动或清理失败。仍有作业运行时，先评估影响。 |
| `INVALID_REG` | 将实际 CPU 拓扑、内存、GPU 与 shard 登记和 `ansible/inventory/host_vars/` 对照，查明注册失败的具体字段。 |

## 新节点显示 Node not found

从 `ansible-playbook` 的第一个报错判断执行到哪一步。

| 现象 | 处理方式 |
| --- | --- |
| 首个任务出现 `UNREACHABLE` | 剧本在写入配置前中止。核对报错的主机名和地址。如果是另一台正在维护的机器，可在本次发布时排除它。 |
| 配置已写入，最后在节点注册检查重试 | 先看上面两条查询结果，确认哪些节点已注册。检查重试的主机名。若它已被排除，确认控制节点仓库已同步包含范围修复的版本。 |
| 新机本身未注册 | 在新机上查看下方的 `slurmd` 日志，并核对主机名、MUNGE 和 `/etc/slurm/slurm.conf`。保留新机参加验收。 |

例如，在控制节点的 `ansible/` 目录临时跳过 4070-02，保留 3090 和控制节点。

```bash
sudo ansible-playbook playbooks/slurm.yml --limit 'all:!epic-cluster-compute-rtx4070-02'
```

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

在故障节点查看 `slurmd` 的报错。

```bash
sudo journalctl -u slurmd --since today --no-pager
```

故障修复且维护结束后，仍处于排空状态的节点按[恢复接单](../developer/05-operations.md#resume-node)处理，确认 `DRAIN` 标记消失。
