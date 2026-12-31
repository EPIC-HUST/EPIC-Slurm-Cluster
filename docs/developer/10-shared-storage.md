---
layout: default
title: 检查网页应用的共享目录
parent: 超级管理员
nav_order: 11
---

<a id="共享存储设计与部署"></a>

<a id="ood-共享目录与数据盘规划"></a>

# 检查网页应用的共享目录

控制节点把会话文件放在 `/srv/epic/ood`。计算节点收到作业后，通过网络文件系统（NFS）访问同一个目录，读取启动脚本、写入连接信息。你要验证的是**这位用户在这台计算节点上能不能读到控制节点提供的文件**。

## 路径与职责

| 路径 | 状态 | 谁使用 |
| --- | --- | --- |
| `/srv/epic/ood` | 仓库已配置 | 控制节点提供共享目录，计算节点按需挂载。存放 Batch Connect、Job Composer 上下文、用户作业目录和配额报告。 |
| `/home`、`/workspace` | 本地存储 | 各主机使用自己的文件系统。A100 的 [`/workspace`](09-a100-node-baseline.md#本地磁盘) 是 RAID0。 |
| 服务器 `/srv/epic/data` → 客户端 `/data` | 规划中 | 供跨节点使用的数据集、模型和结果。尚未指定正式服务器、导出范围和备份责任人。 |
| `/nas`、`/net`、`/nfs-drop` | 旧路径 | 不再使用。需要传文件时，使用获授权的 SSH、`rsync` 或 OOD Remote Files。 |

<a id="ood"></a>

## 检查现有 OOD 共享目录

**控制节点**　执行 `sudo exportfs -v`，`/srv/epic/ood` 的导出范围应包含目标计算节点。

**计算节点**　用实际用户名替换 `visitor`，访问目录以触发挂载。

```bash
sudo -u visitor ls -ld /srv/epic/ood/users/visitor/ondemand/data/sys
findmnt -T /srv/epic/ood/users/visitor -o TARGET,SOURCE,FSTYPE,OPTIONS
```

`SOURCE` 应为 `epic-cluster-controller-01:/srv/epic/ood`。空闲约 300 秒后挂载可自动释放。

<a id="身份与安全边界"></a>
<a id="服务端准备"></a>
<a id="客户端挂载"></a>
<a id="分阶段上线"></a>
<a id="1-在非关键客户端试挂载"></a>
<a id="2-在试点节点检查数据来源"></a>
<a id="3-用测试账号提交作业"></a>
<a id="4-扩展到其他节点"></a>
<a id="故障与维护语义"></a>

## 规划中的科研数据盘

`/data` 尚未上线。原有的[部署方案与试点验证](storage-proposal.md)单独保存，当前节点无需执行其中的安装步骤。
