---
layout: default
title: 手工软件准备
parent: 附录
nav_order: 3
---

# 手工软件准备

全新安装的命令和执行顺序见[部署指南](03-development-records.md)。这张清单用于在已有环境中补查依赖。

如果新节点能接收 Slurm 作业，JupyterLab 却启动不了，先检查这台机器上的运行时。仓库能发布应用和配置，应用要调用的程序仍需超级管理员事先装好。

| 在哪里操作 | 部署前准备 | 接下来运行的剧本 |
| --- | --- | --- |
| 控制节点 | MUNGE、Slurm 控制器、MariaDB 和匹配版本的 SlurmDBD | `slurmdbd.yml`，再核对集群登记和关联 |
| OOD 服务器 | 门户软件、认证和 TLS 准备、NFS 导出依赖、Remote Files 所需工具 | `ood.yml` |
| 计算节点 | 系统与 GPU 驱动、MUNGE、Slurm 执行端、NFS 客户端和应用运行时 | 依[新增节点清单](../developer/07-add-node-checklist.md)分阶段接入 |
| 监控节点和采集目标 | 对应的服务程序、exporter 或容器运行时 | `grafana.yml` 与 `monitoring.yml` |

## SlurmDBD 与 MariaDB

先在控制节点记录现有 Slurm 版本，模拟安装，查看会增加、升级或移除哪些软件包。

```bash
slurmctld -V
apt-cache policy mariadb-server slurmdbd
sudo apt-get --simulate install mariadb-server slurmdbd
```

如果计划会意外替换现有 Slurm 组件，暂停并核对软件源和版本。确认与站点兼容后，再由超级管理员运行 `sudo apt install mariadb-server slurmdbd`。配置数据库、保管密码和发布服务前，先看[超级管理员操作](../developer/06-superadmin.md)。

正式配置完成后，再检查服务、监听地址和记账连接。

```bash
systemctl status mariadb slurmdbd --no-pager
sudo ss -lntp | grep -E ':(3306|6819)\b'
sacctmgr ping
```

MariaDB 应只在本机提供服务。若进程已启动但记账请求仍然失败，按[记账服务故障](../troubleshooting/09-slurmdbd.md)核对认证、连接和日志。

## OOD 计算节点运行时

先从已验收节点取得版本，再按[计算节点环境安装](../developer/08-compute-node-environment.md)准备依赖、独立 Python 环境和 code-server。运行 `ood.yml` 前，在每台承载交互应用的计算节点核对以下入口。

| 应用 | 标准路径 |
| --- | --- |
| Code Server | `/usr/local/bin/code-server` |
| Shell | `/usr/bin/ttyd` |
| JupyterLab | `/opt/jupyterlab/bin/jupyter-lab` |
| TensorBoard | `/opt/tensorboard/bin/tensorboard` |

`ood_compute` 会检查配置中列出的运行时。即便本次只想更新一个应用，缺少其他必需程序也可能让门户部署停在预检阶段。普通 SSH 或已有批处理作业是否可用，需要分别判断。
{: .pg-note }

发布后从 OOD 打开受影响的应用，确认能够连接和读写预期目录。只在某台机器失败时，先对比该节点与基准节点的版本、可执行文件权限和会话挂载。

## 监控二进制

按 inventory 核对目标范围。主机指标由 node_exporter 采集，GPU 指标还依赖声明的 GPU 节点、驱动和 exporter。控制节点需要 Prometheus 和 Grafana。容器镜像、运行目录和版本要求见[计算节点环境](../developer/08-compute-node-environment.md)。

接着按[实验室部署操作](01-lab-deployment.md)发布配置。在 Prometheus 检查目标与最后采样时间，在 Grafana 选择同一节点和时间范围看曲线。目标离线或样本停止更新时，按[监控故障](../troubleshooting/11-monitoring-target.md)逐层排查。
