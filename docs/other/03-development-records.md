---
layout: default
title: 首次部署集群
parent: 超级管理员
nav_order: 20
has_children: true
has_toc: false
---

<a id="开发记录索引"></a>

# 首次部署集群

已有集群只增加一台机器，请直接使用[新增计算节点](../developer/07-add-node-checklist.md)。

以下以一台控制节点、一台 A100 和两台 4070 为例，从空机搭建集群。三台计算节点都接入内网。先完成本页装机和配额设置，再按顺序完成六章。首次启动顺序尚未在空机完整演练。

<a id="已恢复内容的去向"></a>

## 0. 安装系统

安装 Ubuntu Server 24.04 LTS amd64，选择 OpenSSH Server，创建有 sudo 权限的 `administrator`。按下表设置主机名和挂载点。

| 安装时填入的主机名 | 存储与角色 |
| --- | --- |
| `epic-cluster-controller-01` | 系统盘 ext4，`/home` 在 `/` 上。运行网关、Ansible、调度、记账、门户和监控 |
| `epic-cluster-compute-a100-01` | 系统盘分出独立 ext4 `/home`。四块数据盘组成 RAID0，挂载到 `/workspace`。GPU 由 Slurm 分配 |
| `epic-cluster-compute-rtx4070-01`、`epic-cluster-compute-rtx4070-02` | 各自使用本地主目录。允许获授权的 SSH 工作负载与 Slurm 作业并存 |

A100 的四块空白数据盘各划一个等大的 RAID 成员，组成软件 RAID 0，在阵列上创建 ext4 并挂载到 `/workspace`。安装完成后用 `hostname -s` 查看主机名，用 `lsblk -f` 查看挂载点。

<a id="quota"></a>

### 启用 ext4 用户配额

| 主机与实际挂载点 | 软限额 | 硬限额 | 宽限期 |
| --- | ---: | ---: | ---: |
| 控制节点 `/`，含本机 Home | 5 GiB | 无 | 3 天 |
| A100 `/home` | 20 GiB | 30 GiB | 3 天 |
| A100 `/workspace` | 512 GiB | 无 | 7 天 |

以下步骤只处理表中三个挂载点。控制节点处理根文件系统 `/`，两台 4070 跳过。

{% include deploy/ext4-quota.md %}

<a id="从-git-查看原文"></a>

## 按依赖顺序部署

| 阶段 | 进入下一阶段的条件 |
| --- | --- |
| 1 · [控制节点网关与内网](bootstrap-network.md) | 计算节点租约与实际地址一致，默认网关指向控制节点 |
| 2 · [Ansible 与首批用户](bootstrap-ansible.md) | 首批用户和 SSH 授权已同步 |
| 3 · [Slurm 与记账服务](bootstrap-slurm.md) | 节点注册、集群记账和用户关联均可查，分区暂不接收作业 |
| 4 · [门户与交互应用](bootstrap-ood.md) | HTTPS、认证、会话目录和计算节点运行时就绪 |
| 5 · [监控与仪表盘](bootstrap-monitoring.md) | Prometheus 能抓取目标，Grafana 可查到样本 |
| 6 · [配额、开放与验收](bootstrap-acceptance.md) | 分区已开放，普通账号能提交作业 |

从[第 1 章 · 控制节点网关与内网](bootstrap-network.md)开始。
