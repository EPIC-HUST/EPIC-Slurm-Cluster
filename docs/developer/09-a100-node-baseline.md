---
layout: default
title: A100 节点基线与资源边界
parent: 各节点维护状态
grand_parent: 超级管理员
nav_order: 6
---

# A100 节点基线与资源边界

本页记录 `epic-cluster-compute-a100-01` 的硬件、存储和设备访问策略。

## 硬件与 Slurm 登记

在控制节点运行以下命令，和 `ansible/inventory/host_vars/epic-cluster-compute-a100-01.yml` 对照。

```bash
scontrol show node epic-cluster-compute-a100-01
scontrol show partition epic-cluster-compute-a100-01
```

| 核对项 | 仓库声明或硬件记录 |
| --- | --- |
| CPU 拓扑 | 2 个插槽，每个 64 核，每核 1 个线程，合计 128 核 |
| `RealMemory` | 1,024,000 MiB |
| GPU | 8 张 NVIDIA A100 40 GB，每张 4 份，共 32 个 shard |
| 分区 | 与节点同名，`SelectTypeParameters=CR_Core`、`OverSubscribe=NO` |
| 计费权重 | CPU 核 0.1、完整 GPU 1、shard 0.25 |

同一 CPU 核不会同时分给两个 Slurm 作业。作业 cgroup 打开 `ConstrainCores` 和 `ConstrainDevices`，关闭 `ConstrainRAMSpace`。本分区的内存请求用于显示和记账，不能把请求值当作进程的内存硬上限。若资源数量不符，先查[节点注册状态](../troubleshooting/12-node-state.md)。

## 本地磁盘

系统盘承载操作系统、根文件系统和本地 `/home`，不属于数据阵列。四块数据盘组成 RAID0，挂载在 `/workspace`。任一成员盘故障都可能让整个阵列的数据丢失。这里适合放环境、缓存、数据副本和可再生成的结果，重要结果请保留独立副本。
{: .pg-warn }

| 文件系统 | 软限额 | 硬限额 | 宽限期 |
| --- | ---: | ---: | ---: |
| `/home` | 20 GiB | 30 GiB | 3 天 |
| `/workspace` | 512 GiB | 不设 | 7 天 |

配额初始化见[启用 ext4 用户配额](../other/03-development-records.md#quota)。

## SSH 登录会话与 GPU

A100 的普通 SSH 和 VS Code Remote 登录会话进入 `user.slice`，可以使用 CPU、内存和本地文件。物理 GPU 只应在申请到 `gpu` 或 `shard` 的 Slurm 作业中开放。维护时在 A100 上检查设备策略。

```bash
systemctl cat user.slice
systemctl show user.slice -p DevicePolicy -p DeviceAllow
```

2027-01-01 已按[受控节点设备白名单](07-add-node-checklist.md#ssh-gpu)补齐 `DeviceAllow=block-* rw` 和 `DeviceAllow=/dev/ipmi0 rw`。在新的 SSH 会话中，管理员通过 `sudo` 可读取 `/home` 和 `/workspace` 的 ext4 信息及[本地 BMC 信息](05-operations.md#ipmi-local)。8 张物理 GPU 和 8 个 DRM render 节点仍拒绝直接访问。变更期间原有 8 个 Slurm 作业持续运行。

不要放行 `/dev/nvidia[0-7]`、`/dev/nvidia-caps/*`、整个 NVIDIA 字符设备组或 DRM render 节点。

三类会话的 GPU 权限如下。

**普通登录**。用有 SSH 授权的普通账号登录 A100，运行 `nvidia-smi`。会话不应获得物理 GPU 的计算权限。

**Slurm 作业**。用获准账号在控制节点申请一张整卡，检查可见设备。使用 `/tmp` 作为工作目录，避免依赖两台机器的本地目录结构。

```bash
srun --partition=epic-cluster-compute-a100-01 --chdir=/tmp \
  --gres=gpu:1 --time=00:05:00 nvidia-smi -L
```

**管理员维护**。在 A100 上由超级管理员执行 `sudo systemd-run --pty --slice=system.slice nvidia-smi -L`，应能看到全部 8 张卡。

## Rootful 与 rootless Docker

系统 Docker 供 `system.slice` 中的 DCGM Exporter 使用。检查服务、组成员和 socket 权限。

普通用户不应加入 `docker` 组或通过 sudo 启动系统容器。不要把系统 socket 改成所有人可写。Docker 官方将[该组的访问权限](https://docs.docker.com/engine/install/linux-postinstall/#manage-docker-as-a-non-root-user)视为主机 root 级权限。

用户自己的 rootless Docker 需要独立的 daemon、socket 和数据目录。若提供此功能，要求 daemon 和容器在 Slurm 作业内启动并随作业 cgroup 结束。当前仓库未管理这套启动脚本与 NVIDIA runtime 组合。发布使用说明前，应按实际 Docker、NVIDIA Container Toolkit 和 cgroup 版本验证隔离与退出清理，旧笔记不能作为已经验收的证据。

<a id="不再使用的旧机制"></a>

## 重装后如何定位差异

| 现象 | 先检查什么 |
| --- | --- |
| 能提交作业，写文件却提示 `Disk quota exceeded` | 配额由文件系统执行。用 `findmnt -T` 定位实际挂载点，再检查[配额和宽限期](../other/03-development-records.md#quota)。 |
| 节点有 GPU 占用，队列里找不到对应作业 | 先在 Grafana 核对节点和采样时间，再核实进程所属用户、登录会话、作业 cgroup 和容器权限。 |
| 同一个路径在控制节点有文件，计算节点上却为空 | 核实[共享范围](10-shared-storage.md)。Home 和工作盘按主机独立，门户会话目录才通过 NFS 共享。 |
