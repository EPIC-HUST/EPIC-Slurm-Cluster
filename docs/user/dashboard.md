---
layout: default
title: 认识 OOD 首页
parent: 用户指南
nav_order: 1
---

# 认识 OOD 首页

打开 [Open OnDemand（OOD）](https://epic-cluster-controller-01:8443/)，用集群用户名和 OOD 密码登录。第一次访问时，先阅读并确认 **Required Reading**。遇到主机名解析问题，请看[登录说明](01-quick-start.md#hosts)。

## 先看能在哪台机器上运行

在 **Node Status** 里找主机。**Node** 显示简称，鼠标停在名称上可看完整主机名。**Access** 显示你在这台机器上的权限。

| 标记 | 可以做什么 |
| --- | --- |
| Slurm | 提交作业，启动 JupyterLab、Code Server 或 Shell。 |
| SSH | 登录计算节点，用 Remote Files 访问该主机上的文件。 |
| 两个都有 | 可以先通过 SSH 准备文件，再用 Slurm 分配计算资源。 |

**Status** 显示节点状态。**GPU** 和 **CPU** 分别列出空闲量和总量。GPU 余量会把[共享份额](04-shared-resources.md)折算在内。例如 A100 显示 `3 1/4`，表示剩余份额合起来相当于三又四分之一张卡。若其中两张卡各剩一半，也无法把它们拼成一张独占卡。

表里暂时没有数据或显示 **Unavailable** 时，稍后再看。页面可见时，主机和作业列表每 30 秒刷新一次。看到空闲量不代表已经拿到资源，仍需[提交作业](02-jobs.md)等待调度。

## 从 Pinned Apps 打开工具

想写几行代码，从 **JupyterLab** 开始。想跑一整晚的训练，打开 **Job Composer**。要复用多步流程，选择 **Project Manager**。如果应用没有固定在首页，可以在顶部 **Interactive Apps** 或 **Jobs** 菜单里找。

**Disk Quotas** 按主机和目录列出已用空间、软限额与硬限额，每 5 分钟更新。先核对主机，再看目录。超过软限额请在宽限期结束前[清理或转移文件](05-storage.md#检查和清理)。若报告显示已过期，先核实最新用量。

## 找回正在运行的任务

**My Jobs** 按作业号从小到大列出自己的排队和运行作业。按 **ID** 找作业，**Queue** 是目标分区，**Time Used** 显示已用时长。要看详情或取消作业，点击 **Active Jobs**。已经结束的作业从活动列表消失后，可[按作业号查记录](job-status.md)。

回到已有的交互会话时，打开 **My Interactive Sessions**，找到对应作业号再连接。关闭标签页不会结束作业，无需重新申请。
