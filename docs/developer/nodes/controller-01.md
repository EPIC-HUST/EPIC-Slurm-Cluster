---
layout: default
title: Controller-01 控制节点
parent: 各节点维护状态
grand_parent: 超级管理员
nav_order: 1
---

# Controller-01 控制节点

本机负责调度、记账、门户、监控、内网网关和 OOD 文件共享。

`epic-cluster-controller-01` 的正式部署仓库在 `/srv/epic/repos/EPIC-Slurm-Cluster`，远端已切到 `EPIC-HUST/EPIC-Slurm-Cluster`。运行剧本前，在这个目录核对 `git status -sb` 和 `git rev-parse --short HEAD`。仓库更新和配置下发是两步。

## 系统与软件来源

2026-12-31 核对。`slurmctld`、`slurmdbd` 为 `25.11.2-1ubuntu2`，来自 Ubuntu 26.04 默认源。

| Ubuntu / 运行内核 | NVIDIA 驱动及来源 | 系统 CUDA |
| --- | --- | --- |
| 26.04.1 / 7.0.0-48 | 无计算卡配置 | 未见 `nvcc` |

## 本机配置与待办

- **网络** — Netplan 配置在 `/etc/netplan/50-epic-network.yaml`，由 NetworkManager 接管。校园网口 `wan0` 承担唯一默认路由，内网口 `lan0` 为 `192.168.77.251/24`。校园 DNS 已修正。即使 `systemd-networkd` 在运行，也要按接口确认实际管理者。
- **保留服务** — 控制节点仍提供 OOD 的 NFS 导出，蒲公英服务也在运行。不要套用计算节点的卸载步骤。
- **本机配额** — `/home` 位于根文件系统，查询个人配额时指定 `/`。仓库声明软限额 5 GiB、宽限 3 天、不设硬限额。例如查访客时运行 `sudo quota -s -u visitor --filesystem=/`，把用户名换成实际值。
- **配额采集**　本机仍用 `OnBootSec=2min` 和 `OnUnitActiveSec=5min`。仓库已改为每 5 分钟按时钟触发，尚待发布。

[返回各节点维护状态](../12-node-maintenance.md) · [复核命令](../12-node-maintenance.md#如何复核和更新)
