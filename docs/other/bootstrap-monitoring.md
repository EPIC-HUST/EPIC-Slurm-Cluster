---
layout: default
title: 监控与仪表盘
parent: 部署指南
grand_parent: 超级管理员
nav_order: 5
---

# 监控与仪表盘

## 1. 部署位置和端口

| 安装位置 | 手工准备 | 剧本启动的服务及默认端口 |
| --- | --- | --- |
| `all`，含控制节点 | `/usr/local/bin/node_exporter` | `node_exporter`，9100 |
| `gpu_nodes` | 驱动、Docker、NVIDIA Container Toolkit、本地 DCGM 镜像、nvitop 独立环境 | `nvidia-dcgm-exporter`，9400 和 `nvitop-exporter`，5050 |
| `controllers` | Prometheus、同版 promtool 和 Grafana OSS 软件包 | `prometheus`，9090 和 `grafana-server`，3000 |
| `ood_servers` | 上一章安装的 OOD exporter | `ood.yml` 启动的 `ondemand_exporter`，9301 |

将采集端口限制在 Prometheus 可访问的范围内。Grafana 启用了匿名查看，门户菜单直接链接到 3000 和 9090，访问范围由这两个端口的网络规则决定。

## 2. 手工安装主机和控制端程序

<a id="node-exporter"></a>

### 每台主机安装 node_exporter

从 [Prometheus 下载页](https://prometheus.io/download/#node_exporter)下载 `node_exporter` 的 Linux amd64 压缩包。将 `X.Y.Z` 换成下载的版本号，在下载目录执行。

```bash
tar -xzf node_exporter-X.Y.Z.linux-amd64.tar.gz
sudo install node_exporter-X.Y.Z.linux-amd64/node_exporter /usr/local/bin/
node_exporter --version
```

### 控制节点安装 Prometheus

从[同一下载页](https://prometheus.io/download/#prometheus)下载 `prometheus` 的 Linux amd64 压缩包。将 `X.Y.Z` 换成 Prometheus 版本号。两个程序应显示相同的版本。

```bash
tar -xzf prometheus-X.Y.Z.linux-amd64.tar.gz
cd prometheus-X.Y.Z.linux-amd64
sudo install prometheus promtool /usr/local/bin/
prometheus --version
promtool --version
```

## 3. 在每台 GPU 节点准备两个采集程序

在每台 GPU 节点上完成[计算节点环境安装第 3 至 5 节](../developer/08-compute-node-environment.md#3-docker-软件源)，安装 Docker、NVIDIA Container Toolkit 并拉取 DCGM 镜像。然后[安装 nvitop-exporter](../developer/08-compute-node-environment.md#nvitop)。

## 4. 在控制节点安装并启动 Grafana

添加 Grafana 的 Ubuntu 源并安装软件包。

```bash
sudo apt install ca-certificates curl jq
sudo install -d /etc/apt/keyrings
sudo curl -fsSL https://apt.grafana.com/gpg-full.key -o /etc/apt/keyrings/grafana.asc
echo 'deb [signed-by=/etc/apt/keyrings/grafana.asc] https://apt.grafana.com stable main' |
  sudo tee /etc/apt/sources.list.d/grafana.list
sudo apt update
sudo apt install grafana
```

在控制节点启动 Grafana。输出中的 `database` 应为 `ok`。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
sudo ansible-playbook playbooks/grafana.yml
curl -fsS http://127.0.0.1:3000/api/health
```

在管理工作站建立 SSH 隧道，用 `administrator` 打开 [Grafana 登录页](http://127.0.0.1:13000/login)，完成首次密码设置。

```bash
ssh -N -L 13000:127.0.0.1:3000 administrator@epic-cluster-controller-01
```

## 5. 启动采集和 Prometheus

**控制节点**　发布监控配置。就绪接口应返回 `Prometheus Server is Ready.`。

```bash
sudo ansible-playbook playbooks/monitoring.yml
curl -fsS http://127.0.0.1:9090/-/ready
```

## 6. 验收数据

在 Prometheus 的 **Targets** 中查看对应目标，状态应为 `UP`。

| 抓取周期 | 应出现的目标 |
| --- | --- |
| 10 秒 | 每台主机一个 `node`，每台 GPU 节点各一个 `dcgm` 和 `nvitop` |
| 30 秒 | 本机 `prometheus` 和 `grafana` |
| 2 分钟 | `open-ondemand`，以及 `slurm-jobs`、`slurm-nodes`、`slurm-partitions` |
| 5 分钟 | `slurm-scheduler` |

打开 Grafana 的集群仪表盘，确认有新数据。继续[配额与开放](bootstrap-acceptance.md#2-准备-a100-的工作目录和登录限制)。
