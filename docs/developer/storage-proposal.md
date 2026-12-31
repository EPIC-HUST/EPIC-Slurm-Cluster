---
layout: default
title: 科研数据盘方案（未上线）
parent: 安装与维护参考
grand_parent: 超级管理员
nav_order: 10
---

# 科研数据盘方案（未上线）

**这份方案供评审未来的共享数据盘使用。** 当前用户继续按[存储与运行环境](../user/05-storage.md)选择可写位置。网页应用故障请回到[现有共享目录](10-shared-storage.md#ood)。不要将下方示例用于当前运行中的节点。
{: .pg-warn }

## 规划中的科研数据盘

所有尖括号都代表待确认的参数。先确定存储服务器、可信客户端范围、底层文件系统、冗余、容量、配额、快照、备份恢复和维护责任人。不要让 `/home`、Slurm 状态、MUNGE、OOD、软件环境或节点启动依赖 `/data`。

## 身份与安全边界

- 服务端与客户端对同一用户使用相同的数值 UID/GID，先核对用户和组，再开放写入。
- 只允许受控集群网络里的指定客户端访问。初期计划使用 `sec=sys`，如果网络或客户端不可信，先设计 Kerberos 身份和密钥管理。
- 保留 `root_squash`、`sync`、`no_subtree_check`。客户端使用 `nosuid,nodev`，不存放依赖 setuid 或设备文件语义的内容。
- 不在仓库里记录凭据，不使用可写的通配导出。备份需要独立验证恢复能力。

## 服务端准备

以下示例将已挂载的 `/srv/epic/data` 导出给指定的客户端。

```text
# /etc/exports.d/epic-data.exports
/srv/epic/data <cluster-cidr>(rw,sync,sec=sys,root_squash,no_subtree_check)
```

应用导出配置。输出应列出指定的路径和客户端。

```bash
sudo exportfs -rav
sudo exportfs -v
```

## 客户端挂载

在试点节点的 `/etc/fstab` 添加以下条目。

```text
<storage-host>:/srv/epic/data /data nfs4 rw,hard,_netdev,nofail,nosuid,nodev,x-systemd.automount 0 0
```

`hard` 会让正在读写的进程等待服务恢复。`_netdev`、`nofail` 和 `x-systemd.automount` 用于降低启动时对存储的依赖，访问失联的共享盘仍可能阻塞。不要让登录脚本、系统服务和例行目录遍历自动触发访问。Linux [nfs(5)](https://man7.org/linux/man-pages/man5/nfs.5.html) 说明了 `soft` 的数据损坏风险，挂载依赖关系见 [systemd.mount](https://www.freedesktop.org/software/systemd/man/latest/systemd.mount.html)。

启动自动挂载单元，状态应为 `active`。

```bash
sudo install -d -m 0755 /data
sudo systemctl daemon-reload
sudo systemctl start data.automount
systemctl status data.automount --no-pager
```

## 分阶段上线

### 在试点节点验证读写

用测试账号访问共享路径。`findmnt` 的来源应为指定的存储服务器。

```bash
sudo -u visitor ls -ld /data/acceptance/visitor
findmnt -T /data/acceptance/visitor -o TARGET,SOURCE,FSTYPE,OPTIONS
```

在共享目录创建临时文件。

```bash
sudo -u visitor mktemp /data/acceptance/visitor/write-test.XXXXXX
```

### 用测试账号提交作业

将 `file` 换成刚创建的文件路径，向试点分区提交读写测试。

```bash
partition=epic-cluster-compute-rtx4070-02
file=/data/acceptance/visitor/write-test.XXXXXX
srun -p "$partition" -t 00:05:00 --chdir=/tmp bash -c 'test -r "$1" && test -w "$1" && echo OK' _ "$file"
```

输出 `OK` 后，按相同挂载步骤接入其余计算节点和控制节点。

## 故障与维护语义

存储离线时暂停依赖 `/data` 的新作业。恢复后，按试点节点的读写测试确认挂载可用，再恢复作业。
