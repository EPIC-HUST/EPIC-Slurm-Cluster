---
layout: default
title: 服务巡检与节点维护
parent: 系统运维
nav_order: 1
---

<a id="系统运维"></a>

# 服务巡检与节点维护

准备重启、升级内核或调整网络时，先查[各节点维护状态](12-node-maintenance.md)。两台 4070 的网络和驱动安装方式不同，A100 另有本机启动服务。维护后按对应条目复查并更新结果。

一台机器没有接到作业，先看 Slurm 是否能联系控制器，再看节点、分区和队列。只有网页异常时，跳到[监控与 OOD](#监控与-ood)。以下检查默认在控制节点执行，涉及系统权限的命令由超级管理员运行。

## 服务状态

```bash
scontrol ping
sacctmgr ping
systemctl is-active munge slurmctld mariadb slurmdbd
systemctl is-active apache2 nfs-kernel-server ondemand_exporter
systemctl is-active prometheus grafana-server
```

前两项分别检查调度控制器和记账服务能否响应，预期都返回 `is UP`。`is-active` 的输出与服务名一一对应。若有异常，用服务名查看最近日志，例如 `sudo journalctl -u slurmdbd --since '30 minutes ago'`。服务显示 `active` 但请求失败时，检查客户端配置和认证。

| 哪里出了问题 | 下一步 |
| --- | --- |
| `sacctmgr ping` 失败 | 查 `/var/log/slurm/slurmdbd.log` 和 [SlurmDBD 或 MariaDB](../troubleshooting/09-slurmdbd.md)。 |
| 节点不注册 | 对照控制节点的 `/var/log/slurm/slurmctld.log` 和计算节点的 `/var/log/slurm/slurmd.log`，核查 MUNGE 和时间同步。 |
| 页面打不开或只有一人登录异常 | 分别查 `/var/log/apache2/` 和该用户在 `/var/log/ondemand-nginx/` 下的日志。 |
| Grafana 缺图 | 先查 Prometheus 对应目标的抓取状态，再查 `prometheus`、`grafana-server` 和目标服务的 journal。 |

## Slurm 和节点

```bash
sinfo -N -l
scontrol show partition
scontrol show nodes
squeue
```

计划维护时，把下面的示例换成目标节点。先核对现有 `State` 和 `Reason`。如果别人已经设了维护状态，请先和负责人确认。异常的 `DOWN`、`DRAIN` 或 `INVALID_REG` 按[节点状态故障](../troubleshooting/12-node-state.md)排查。

```bash
node=epic-cluster-compute-rtx4070-02
scontrol show node "$node"
scontrol show partition "$node"
squeue -w "$node"
```

确定停机窗口后，停止分配新作业。已有作业会继续运行。

```bash
scontrol update NodeName="$node" State=DRAIN Reason="maintenance"
squeue -w "$node"
scontrol show node "$node"
```

**等正在运行或收尾的作业全部结束，并确认没有人通过 SSH 使用这台机器，再停服务。** `DRAIN` 只影响 Slurm 调度。自由计算节点上还可能有直接登录启动的进程。
{: .pg-warn }

维护结束后，在**计算节点**检查 `systemctl is-active munge slurmd`。GPU 节点还要从有设备权限的维护会话检查 `nvidia-smi -L`。回到**控制节点**确认节点重新注册，CPU、内存和 GRES 与 host vars 一致，故障原因已经解除。

**恢复接单前先补齐身份和授权。** 如果维护期间延后过这台机器的用户部署，保持 `DRAIN`，按[离线节点的延后与恢复](../admin/users.md#离线节点的延后与恢复)执行 `epic-user` 的预览、检查和部署。确认积压任务已补齐，再恢复 Slurm 调度。

```bash
scontrol update NodeName="$node" State=RESUME
sinfo -N -n "$node" -l
scontrol show node "$node"
```

确认分区允许接单，节点处于空闲或正常分配状态。若再次掉线，保留原因和日志，暂停开放。

## 配额和存储

在用户写文件的机器上查询。把 `visitor` 换成实际用户名。控制节点的 `/home` 属于根文件系统，配额命令要指定 `/`。

```bash
findmnt -T /home
sudo quota -s -u visitor --filesystem=/
```

在 **A100** 上分别检查两个本地挂载点。

```bash
findmnt -T /home
findmnt -T /workspace
sudo quota -s -u visitor --filesystem=/home
sudo quota -s -u visitor --filesystem=/workspace
```

控制节点根分区软限为 5 GiB，宽限 3 天，没有硬限。A100 的限额和 RAID0 风险见[本地磁盘](09-a100-node-baseline.md#本地磁盘)。两台 RTX 4070 的 host vars 未声明这套配额。

在声明了配额的主机上，检查采集时间和共享报告。若本地配额正常、网页报告过期，先排查采集任务及 [OOD 共享目录](10-shared-storage.md#ood)，避免重复设置用户限额。

```bash
systemctl status epic-disk-quota-collector.timer --no-pager
sudo journalctl -u epic-disk-quota-collector.service -n 30
ls -lt /srv/epic/ood/quota
```

<a id="bmc现在挂了"></a>
<a id="bmc"></a>

## 通过 BMC 维护硬件

旧记录标注 BMC 曾不可用。操作前向设备负责人核实堡垒机、目标管理口和可用性，预留现场恢复方式。若确认仍使用下列地址，可在维护人员的本机建立转发。

```bash
ssh -N -L 127.0.0.1:8443:192.168.100.2:443 maintain@222.20.76.74
```

保持终端打开，在本机访问 `https://localhost:8443`，核实目标设备身份。结束后按 Ctrl+C 关闭隧道。BMC 账号独立管理，凭据不写入仓库或 Ansible 变量。

## 监控与 OOD

- **监控**。在计算节点查 `systemctl is-active node_exporter`，GPU 节点另查 `systemctl is-active nvitop-exporter nvidia-dcgm-exporter`。Prometheus 中的目标名应与 inventory 一致。目标离线时按[监控故障](../troubleshooting/11-monitoring-target.md)排查。
- **门户**。能登录但启动应用失败，先看作业号、运行节点和[会话目录](../troubleshooting/08-ood-session-storage.md)。只有首页节点状态过期时，查[节点快照](06-superadmin.md#dashboard)。
- **需要改配置时**，按[超级管理员操作](06-superadmin.md)选择对应剧本。从空机重建服务时，按[部署指南](../other/03-development-records.md)逐项验收。
