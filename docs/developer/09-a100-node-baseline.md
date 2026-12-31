---
layout: default
title: A100 节点基线与资源边界
parent: 系统运维
nav_order: 5
---

# A100 节点基线与资源边界

重启前先看 [A100 维护状态](12-node-maintenance.md#a100)，核对本机网卡协商服务、网络配置和待验证事项。

维护 `epic-cluster-compute-a100-01` 时，先确认要改的设置由谁管理。Slurm 登记和配额限额由 Ansible 管理。RAID、文件系统初始化和普通登录会话的设备限制需要在主机上核实，重跑剧本无法恢复这些本机配置。

## 硬件与 Slurm 登记

在控制节点运行以下命令，和 `ansible/inventory/host_vars/epic-cluster-compute-a100-01.yml` 对照。

```bash
node=epic-cluster-compute-a100-01
scontrol show node "$node"
scontrol show partition "$node"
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

在 A100 上核实挂载和配额。`findmnt -T` 返回包含该目录的文件系统，核对 `TARGET` 是否正是预期挂载点，避免在未挂载的数据盘目录里把文件写入根分区。

```bash
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS
cat /proc/mdstat
findmnt -T /home
findmnt -T /workspace
sudo quotaon -p /home
sudo quotaon -p /workspace
```

| 文件系统 | 软限额 | 硬限额 | 宽限期 |
| --- | ---: | ---: | ---: |
| `/home` | 20 GiB | 30 GiB | 3 天 |
| `/workspace` | 512 GiB | 不设 | 7 天 |

宿主机必须先按实际文件系统完成用户配额初始化，包括核对 `usrquota`、`quotacheck` 和 `quotaon` 是否适用。已有数据盘不要照搬新盘初始化步骤。`disk_quotas.yml` 设置限额、宽限期和采集定时器，`epic-user` 部署只处理相应用户的限额。没有硬限额的文件系统仍会在超过软限且宽限期结束后限制写入。

如果网页显示与表中不符，先用 `sudo quota -s -u visitor --filesystem=/workspace` 查询具体用户，替换示例用户名。区分本地策略尚未部署和[采集报告过期](05-operations.md#配额和存储)，再处理差异。

## SSH 登录会话与 GPU

A100 的普通 SSH 和 VS Code Remote 登录会话进入 `user.slice`，可以使用 CPU、内存和本地文件。物理 GPU 只应在申请到 `gpu` 或 `shard` 的 Slurm 作业中开放。维护时在 A100 上检查设备策略。

```bash
systemctl cat user.slice
systemctl show user.slice -p DevicePolicy -p DeviceAllow
```

本机 drop-in 为 `/etc/systemd/system/user.slice.d/no-gpu.conf`。它默认限制设备访问，只放行 Shell、PTY、随机数、FUSE 和 NVIDIA 控制面所需设备。不要放行 `/dev/nvidia[0-7]`、`/dev/nvidia-caps/*`、整个 `char-195:*` 或 DRM render 节点。该文件尚未纳入仓库管理。重装前请从可信运行节点备份并审阅实际内容。

在维护窗口验证以下三条路径。测试作业需要可调度的分区和有权限的账号，节点仍处于 `DRAIN` 时先完成本机检查。

**普通登录**。用有 SSH 授权的普通账号登录 A100，运行 `nvidia-smi`。会话不应获得物理 GPU 的计算权限。

**Slurm 作业**。用获准账号在控制节点申请一张整卡，检查可见设备。使用 `/tmp` 作为工作目录，避免依赖两台机器的本地目录结构。

```bash
srun --partition=epic-cluster-compute-a100-01 --chdir=/tmp \
  --gres=gpu:1 --time=00:05:00 nvidia-smi -L
```

**管理员维护**。在 A100 上由超级管理员执行 `sudo systemd-run --pty --slice=system.slice nvidia-smi -L`，应能看到全部 8 张卡。

若普通会话能直接使用 GPU，先核对登录会话所在的 slice、设备规则和容器权限。只有作业内设备异常时，按[作业内 GPU 不可见](../troubleshooting/04-gpu-visibility.md)检查申请、GRES 和 cgroup。

## Rootful 与 rootless Docker

系统 Docker 供 `system.slice` 中的 DCGM Exporter 使用。检查服务、组成员和 socket 权限。

```bash
systemctl is-active docker
getent group docker
stat -c '%A %U:%G %n' /var/run/docker.sock
systemctl status nvidia-dcgm-exporter --no-pager
```

普通用户不应加入 `docker` 组或通过 sudo 启动系统容器。不要把系统 socket 改成所有人可写。Docker 官方将[该组的访问权限](https://docs.docker.com/engine/install/linux-postinstall/#manage-docker-as-a-non-root-user)视为主机 root 级权限。

用户自己的 rootless Docker 需要独立的 daemon、socket 和数据目录。若提供此功能，要求 daemon 和容器在 Slurm 作业内启动并随作业 cgroup 结束。当前仓库未管理这套启动脚本与 NVIDIA runtime 组合。发布使用说明前，应按实际 Docker、NVIDIA Container Toolkit 和 cgroup 版本验证隔离与退出清理，旧笔记不能作为已经验收的证据。

<a id="不再使用的旧机制"></a>

## 重装后如何定位差异

| 现象 | 先检查什么 |
| --- | --- |
| 能提交作业，写文件却提示 `Disk quota exceeded` | 配额由文件系统执行。用 `findmnt -T` 定位实际挂载点，再检查[配额和宽限期](../other/bootstrap-acceptance.md#quota)。 |
| 节点有 GPU 占用，队列里找不到对应作业 | 先在 Grafana 核对节点和采样时间，再核实进程所属用户、登录会话、作业 cgroup 和容器权限。 |
| 同一个路径在控制节点有文件，计算节点上却为空 | 核实[共享范围](10-shared-storage.md)。Home 和工作盘按主机独立，门户会话目录才通过 NFS 共享。 |

## 现场核验

交接时记录磁盘布局、两个挂载点、实际配额、三类会话的设备可见性和 exporter 状态。任一项与预期不符，保留证据并限制受影响的使用方式。节点登记失败时不要顺带重建 RAID、重置配额或放宽设备权限。
