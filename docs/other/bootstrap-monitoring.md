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

在每台主机安装 `node_exporter`。从 [Prometheus 下载页](https://prometheus.io/download/)取各自的 Linux amd64 版本号和 SHA-256。安装完成后会显示版本。

```bash
install_epic_metrics_binary() (
  set -eu
  component="$1"
  case "$component" in
    node_exporter) files=(node_exporter) ;;
    prometheus) files=(prometheus promtool) ;;
    *) exit 2 ;;
  esac
  read -rp "$component 版本号（不带 v）: " version
  read -rp '压缩包 SHA-256: ' digest
  dir="$component-${version:?}.linux-amd64"
  url="https://github.com/prometheus/$component/releases/download/v$version"
  cd "$(mktemp -d)"
  curl -fSL "$url/$dir.tar.gz" -o "$dir.tar.gz"
  printf '%s  %s\n' "${digest:?}" "$dir.tar.gz" | sha256sum -c -
  tar -xzf "$dir.tar.gz"
  for file in "${files[@]}"; do
    sudo install -o root -g root -m 0755 "$dir/$file" "/usr/local/bin/$file"
    "/usr/local/bin/$file" --version
  done
)
install_epic_metrics_binary node_exporter
```

仅在**控制节点**继续执行。核对两个程序输出的版本一致。

```bash
install_epic_metrics_binary prometheus
```

## 3. 在每台 GPU 节点准备两个采集程序

按[计算节点环境安装](../developer/08-compute-node-environment.md#3-docker-软件源)第 3、4 节安装 Docker 和 NVIDIA Container Toolkit。

从 [NVIDIA 镜像仓库](https://catalog.ngc.nvidia.com/orgs/nvidia/teams/k8s/containers/dcgm-exporter)选取与驱动兼容的 DCGM 镜像，输入摘要。容器应列出本机 GPU。

```bash
read -rp 'DCGM 镜像的 SHA-256（不带 sha256:）: ' digest
image="nvcr.io/nvidia/k8s/dcgm-exporter@sha256:${digest:?}"
sudo docker pull "$image" &&
  sudo docker tag "$image" nvcr.io/nvidia/k8s/dcgm-exporter:latest
sudo docker run --rm --pull never --gpus all --entrypoint nvidia-smi \
  nvcr.io/nvidia/k8s/dcgm-exporter:latest -L
```

安装 [nvitop-exporter](https://pypi.org/project/nvitop-exporter/)，最后一条应输出帮助信息。

```bash
sudo apt-get install python3-venv
read -rp 'nvitop-exporter 版本号: ' nvitop_version
sudo python3 -m venv /opt/nvitop-exporter
sudo /opt/nvitop-exporter/bin/python -m pip install "nvitop-exporter==${nvitop_version:?}"
/opt/nvitop-exporter/bin/nvitop-exporter --help
```

## 4. 在控制节点安装并启动 Grafana

添加 Grafana 的 Ubuntu 源并安装软件包。

```bash
sudo apt-get install ca-certificates curl gnupg jq
tmpdir="$(mktemp -d)"
curl -fsSL https://apt.grafana.com/gpg-full.key -o "$tmpdir/grafana.asc"
sudo install -d -m 0755 /etc/apt/keyrings
sudo install -m 0644 "$tmpdir/grafana.asc" /etc/apt/keyrings/grafana.asc
echo 'deb [signed-by=/etc/apt/keyrings/grafana.asc] https://apt.grafana.com stable main' |
  sudo tee /etc/apt/sources.list.d/grafana.list
sudo apt-get update
sudo apt-get install grafana
```

在[控制节点部署终端](bootstrap-ansible.md#first)启动 Grafana，健康接口的 `database` 应返回 `ok`。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
epic_playbook playbooks/grafana.yml
curl -fsS http://127.0.0.1:3000/api/health
```

在管理工作站建立 SSH 隧道，用 `administrator` 打开 [Grafana 登录页](http://127.0.0.1:13000/login)，完成首次密码设置。

```bash
ssh -N -L 127.0.0.1:13000:127.0.0.1:3000 administrator@epic-cluster-controller-01
```

## 5. 启动采集和 Prometheus

**控制节点**　发布监控配置。就绪接口应返回 `Prometheus Server is Ready.`。

```bash
epic_playbook playbooks/monitoring.yml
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
