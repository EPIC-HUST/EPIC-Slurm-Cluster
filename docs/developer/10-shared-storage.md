---
layout: default
title: OOD 共享目录与数据盘规划
parent: 系统运维
nav_order: 6
---

<a id="共享存储设计与部署"></a>

# OOD 共享目录与数据盘规划

**网页应用打不开，先查 `/srv/epic/ood`。** 这是当前门户和计算节点交换会话文件的 NFS 目录。科研数据共享盘 `/data` 仍在规划，不能把它写进现行作业脚本或当作备份位置。
{: .pg-note }

## 路径与职责

| 路径 | 状态 | 谁使用 |
| --- | --- | --- |
| `/srv/epic/ood` | 仓库已配置 | 控制节点提供共享目录，计算节点按需挂载。存放 Batch Connect、Job Composer 上下文、用户作业目录和配额报告。 |
| `/home`、`/workspace` | 本地存储 | 各主机使用自己的文件系统。A100 的 [`/workspace`](09-a100-node-baseline.md#本地磁盘) 是 RAID0。 |
| 服务器 `/srv/epic/data` → 客户端 `/data` | 规划中 | 供跨节点使用的数据集、模型和结果。尚未指定正式服务器、导出范围和备份责任人。 |
| `/nas`、`/net`、`/nfs-drop` | 旧路径 | 不再使用。需要传文件时，使用获授权的 SSH、`rsync` 或 OOD Remote Files。 |

<a id="ood"></a>

## 检查现有 OOD 共享目录

先确认受影响的用户和作业节点。在**控制节点**检查导出结果。`ood_controller` 按 `compute_nodes` 逐台生成规则，使用 `ansible_host` 或稳定主机名，选项为 `rw,sync,no_subtree_check,root_squash`。如果新节点不在导出列表里，先核对 inventory、主机名解析和最近一次 `ood.yml` 部署。

```bash
sudo exportfs -v
systemctl is-active nfs-kernel-server
ls -ld /srv/epic/ood/users /srv/epic/ood/quota
```

在**受影响的计算节点**检查自动挂载单元。以下以 `visitor` 为例，请换成实际存在且已部署的用户。第一次访问目录会触发挂载。

```bash
systemctl status srv-epic-ood.automount --no-pager
getent passwd visitor
sudo -u visitor ls -ld /srv/epic/ood/users/visitor/ondemand/data/sys
findmnt -T /srv/epic/ood/users/visitor -o TARGET,SOURCE,FSTYPE,OPTIONS
sudo journalctl -u srv-epic-ood.mount -n 30
```

预期来源是 `epic-cluster-controller-01:/srv/epic/ood`。空闲约 300 秒后挂载可以释放，自动挂载单元仍在等待访问。只有 `autofs` 记录时，还不能说明 NFS 已成功挂载。目录存在但访问被拒绝时，比对两端的 UID/GID 和目录权限。不要通过放宽所有人的写权限或取消 `root_squash` 处理单个账号故障。

当前 `srv-epic-ood.mount` 使用 `softerr,timeo=50,retrans=2,retry=0,_netdev,nofail`，并设置 20 秒挂载超时。它服务于门户上下文，不能照搬到下面的科研数据盘。进一步排查见[会话存储故障](../troubleshooting/08-ood-session-storage.md)。

## 规划中的科研数据盘

本页余下部分是上线方案，所有尖括号都代表待确认的参数。先确定存储服务器、可信客户端范围、底层文件系统、冗余、容量、配额、快照、备份恢复和维护责任人。不要让 `/home`、Slurm 状态、MUNGE、OOD、软件环境或节点启动依赖 `/data`。

## 身份与安全边界

- 服务端与客户端对同一用户使用相同的数值 UID/GID，先核对用户和组，再开放写入。
- 只允许受控集群网络里的指定客户端访问。初期计划使用 `sec=sys`，如果网络或客户端不可信，先设计 Kerberos 身份和密钥管理。
- 保留 `root_squash`、`sync`、`no_subtree_check`。客户端使用 `nosuid,nodev`，不存放依赖 setuid 或设备文件语义的内容。
- 不在仓库里记录凭据，不使用可写的通配导出。备份需要独立验证恢复能力。

## 服务端准备

本仓库不会创建阵列或格式化设备。只有在文件系统已挂载且内容和权限核对完成后，才考虑以下示例。先用 `findmnt -T /srv/epic/data` 确认真实存储，避免误导出系统盘上的空目录。

```text
# /etc/exports.d/epic-data.exports
/srv/epic/data <cluster-cidr>(rw,sync,sec=sys,root_squash,no_subtree_check)
```

确认 NFSv4 命名空间中客户端实际可用的路径。`exportfs -rav` 会重新应用导出配置，影响范围包括其他导出。请先审阅差异，在计划窗口内执行，再检查服务和实际导出范围。

```bash
sudo exportfs -rav
sudo exportfs -v
sudo systemctl is-active nfs-server
```

## 客户端挂载

先在非关键客户端用临时挂载点验证导出和权限。通过后，确认正式挂载点没有需要保留的本地数据，按实际服务器和路径填写 `/etc/fstab`。示例假设 NFSv4 客户端能直接看到服务端的完整路径。

```text
<storage-host>:/srv/epic/data /data nfs4 rw,hard,_netdev,nofail,nosuid,nodev,x-systemd.automount 0 0
```

`hard` 会让正在读写的进程等待服务恢复。`_netdev`、`nofail` 和 `x-systemd.automount` 用于降低启动时对存储的依赖，访问失联的共享盘仍可能阻塞。不要让登录脚本、系统服务和例行目录遍历自动触发访问。Linux [nfs(5)](https://man7.org/linux/man-pages/man5/nfs.5.html) 说明了 `soft` 的数据损坏风险，挂载依赖关系见 [systemd.mount](https://www.freedesktop.org/software/systemd/man/latest/systemd.mount.html)。

以下命令用于首次启用测试节点的自动挂载。已有挂载或正在写入时不要按首次启用流程重启单元。

```bash
sudo install -d -m 0755 /data
sudo systemctl daemon-reload
sudo systemctl start data.automount
systemctl status data.automount --no-pager
```

## 分阶段上线

### 1. 在非关键客户端试挂载

在服务端验证存储、容量告警、允许范围和恢复方式，准备只有测试用户可写的目录。临时客户端先验证跨用户隔离及大文件读写，比较文件校验值。

### 2. 在试点节点检查数据来源

选一台计算节点启用 `/data`。比较两端 `getent passwd visitor` 和 `id visitor` 的输出，换成实际测试账号。以下假定已在服务端准备好 `/data/acceptance/visitor` 对应的目录。

```bash
sudo -u visitor ls -ld /data/acceptance/visitor
findmnt -T /data/acceptance/visitor -o TARGET,SOURCE,FSTYPE,OPTIONS
```

确认来源、文件系统类型和挂载参数正确后再写入。使用唯一临时文件名，记下输出路径，并在服务端核对同一文件。

```bash
sudo -u visitor mktemp /data/acceptance/visitor/write-test.XXXXXX
```

### 3. 用测试账号提交作业

在控制节点切换为有 Slurm 授权的同一个测试账号。把 `partition`、`file` 换成试点分区和上一步生成的真实路径。指定 `/tmp` 为工作目录，控制节点暂时无需挂载 `/data`。

```bash
partition=epic-cluster-compute-rtx4070-02
file=/data/acceptance/visitor/write-test.XXXXXX
srun -p "$partition" -t 00:05:00 --chdir=/tmp test -r "$file"
srun -p "$partition" -t 00:05:00 --chdir=/tmp --gres=gpu:1 test -w "$file"
```

每次运行 `srun` 后立刻执行 `echo $?`，两个测试都应以 0 退出。再用短 CPU 和 GPU 作业实际读写测试数据并校验，确认未授权账号无法访问。
### 4. 扩展到其他节点

逐台扩展到其他计算节点，最后接入控制节点。任一步失败都暂停扩展。全部验收后，更新本页状态、用户文档和上线公告。

## 故障与维护语义

存储离线时，暂停依赖 `/data` 的新作业，排查活跃 I/O 和服务端状态。已在读写的进程可能一直等待。不要为此重启 Slurm、SSH 或无关节点。计划维护前先公告并等写入结束。恢复后从一台客户端验证真实挂载、读写和校验结果，再恢复其他客户端和作业。
