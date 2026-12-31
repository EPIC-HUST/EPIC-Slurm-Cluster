---
layout: default
title: 手工软件准备
parent: 安装与维护参考
grand_parent: 超级管理员
nav_order: 2
---

# 手工软件准备

| 在哪里操作 | 部署前准备 | 接下来运行的剧本 |
| --- | --- | --- |
| 控制节点 | MUNGE、Slurm 控制器、MariaDB 和匹配版本的 SlurmDBD | `slurmdbd.yml`，再核对集群登记和关联 |
| OOD 服务器 | 门户软件、认证和 TLS 准备、NFS 导出依赖、Remote Files 所需工具 | `ood.yml` |
| 计算节点 | 系统与 GPU 驱动、MUNGE、Slurm 执行端、NFS 客户端和应用运行时 | 依[新增节点清单](../developer/07-add-node-checklist.md)分阶段接入 |
| 监控节点和采集目标 | 对应的服务程序、exporter 或容器运行时 | `grafana.yml` 与 `monitoring.yml` |

## SlurmDBD 与 MariaDB

按[Slurm 与记账服务](bootstrap-slurm.md)安装 MariaDB 和 SlurmDBD。控制节点执行 `sacctmgr ping` 应返回 `UP`。

## OOD 计算节点运行时

按[运行时安装](../developer/08-compute-node-environment.md#7-ood-interactive-apps-运行时)在每台计算节点安装以下程序。

| 应用 | 标准路径 |
| --- | --- |
| Code Server | `/usr/local/bin/code-server` |
| Shell | `/usr/bin/ttyd` |
| JupyterLab | `/opt/jupyterlab/bin/jupyter-lab` |
| TensorBoard | `/opt/tensorboard/bin/tensorboard` |

## 监控二进制

[监控安装步骤](bootstrap-monitoring.md)给出了各组件的安装位置和命令。部署后，在 Prometheus **Targets** 查看各目标是否为 `UP`。
