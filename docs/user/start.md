---
layout: default
title: 快速入门
nav_order: 3
has_children: true
has_toc: false
---

# 快速入门

想先试试集群？选一个小实验就能跑通从登录到查看结果的全过程。两个实验都只用浏览器和 1 个 CPU 核，无需 GPU 或 SSH 登录权限。

## 先准备好账号

请管理员开通 OOD 登录和至少一台计算节点的 Slurm 作业权限。打开 [Open OnDemand（OOD）](https://epic-cluster-controller-01:8443/)，用集群用户名和 OOD 独立密码登录。如果浏览器找不到主机名，请看[如何设置 hosts](01-quick-start.md#hosts)。

## 选一种方式试跑

| 想怎么运行 | 跟着做 | 怎么知道成功了 |
| --- | --- | --- |
| 一边写代码，一边看结果 | [在 JupyterLab 里运行 Python](01-quick-start.md) | 看到作业号、计算节点和结果 `55`，再结束会话。 |
| 一次提交，过会儿回来取结果 | [提交第一个批处理作业](first-batch.md) | 看到同样的计算结果，在作业记录里确认 `COMPLETED`。 |

第一步就卡住了？[认识 OOD 首页](dashboard.md)会带你找到授权、配额和作业状态。准备跑自己的实验时，到[用户指南](index.md)选择提交方式、准备运行环境和数据。
