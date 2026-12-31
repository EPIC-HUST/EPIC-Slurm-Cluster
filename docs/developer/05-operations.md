---
layout: default
title: 巡检和重启计算节点
parent: 超级管理员
nav_order: 3
---

<a id="系统运维"></a>
<a id="服务巡检与节点维护"></a>

# 巡检和重启计算节点

## 服务状态

在控制节点按需查询对应服务。

| 目标 | 命令 | 正常结果 |
| --- | --- | --- |
| 调度器 | `scontrol ping` | `UP` |
| 记账服务 | `sacctmgr ping` | `UP` |
| 门户与共享目录 | `systemctl is-active apache2 nfs-kernel-server` | `active` |
| 监控 | `systemctl is-active prometheus grafana-server` | `active` |

## Slurm 和节点

在控制节点用 `sinfo -N -l` 查看节点状态，`squeue -w 节点名` 查看分配给它的作业。

<a id="maintenance"></a>

### 1. 暂停接单

**控制节点**　将下文的 `epic-cluster-compute-example-01` 换成要维护的节点名。

```bash
sudo scontrol update NodeName=epic-cluster-compute-example-01 State=DRAIN Reason="maintenance"
scontrol show node epic-cluster-compute-example-01
squeue -w epic-cluster-compute-example-01
```

节点应出现 `DRAIN` 标记。等已有作业结束，自由节点还需等普通 SSH 任务结束。

### 2. 重启计算节点

**目标计算节点**　执行 `sudo reboot`。重新登录后运行 `uptime -s`，输出应为本次启动时间。

<a id="resume-node"></a>

### 3. 恢复接单

**控制节点**　若维护期间延后了[用户同步](../admin/index.md#离线节点的延后与恢复)，先恢复该节点的同步。

```bash
sudo scontrol update NodeName=epic-cluster-compute-example-01 State=RESUME
sinfo -N -n epic-cluster-compute-example-01 -l
```

节点应退出 `DRAIN`，变为空闲或开始运行作业。

## 配额和存储

在数据所在主机执行 `sudo quota -s -u visitor --filesystem=/`。将 `visitor` 和 `/` 换成用户名和挂载点。输出列出已用量、软限额和硬限额。

<a id="bmc现在挂了"></a>
<a id="bmc"></a>

## 通过 BMC 维护硬件

从[地址表](11-network-address-plan.md#地址分配)找到服务器的 BMC（带外管理）地址。登录管理界面，打开远程控制台，即可查看服务器画面。

<a id="ipmi-local"></a>

### SSH 中的 ipmitool 提示找不到设备

在目标计算节点执行以下只读检查。`-I open` 通过本机 IPMI 接口访问 BMC，无需先知道管理口地址。

```bash
ls -l /dev/ipmi0
systemctl show user.slice -p DevicePolicy -p DeviceAllow
sudo ipmitool -I open mc info
```

若 `/dev/ipmi0` 存在，仍报 `No such file or directory`，可用 `sudo strace -e openat ipmitool -I open mc info 2>&1 | grep /dev/ipmi` 查看每次打开设备的结果。3090 首次打开 `/dev/ipmi0` 返回 `EPERM`，随后尝试的两个备用路径返回 `ENOENT`，最终只显示路径不存在。

若 `DevicePolicy=closed` 且缺少 IPMI 规则，按[受控节点设备白名单](07-add-node-checklist.md#ssh-gpu)在 `/etc/systemd/system/user.slice.d/no-gpu.conf` 的 `[Slice]` 下补入 `DeviceAllow=/dev/ipmi0 rw`，执行 `sudo systemctl daemon-reload` 后重试。保留设备的 `0600 root:root` 权限，无需重启 `user.slice` 或 BMC。

A100-01 和 3090-01 均可用 `sudo ipmitool -I open lan print 1` 核对当前管理口地址和 DHCP 状态。其他机型先确认 LAN 通道号。

## 监控与 OOD

[监控目标离线](../troubleshooting/11-monitoring-target.md) · [网页应用连接失败](../troubleshooting/03-interactive-app.md) · [共享目录挂载失败](../troubleshooting/08-ood-session-storage.md)
