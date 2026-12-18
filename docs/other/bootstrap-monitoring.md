---
layout: default
title: 监控与仪表盘
parent: 部署指南
grand_parent: 附录
nav_order: 5
---

# 监控与仪表盘

[门户](bootstrap-ood.md)已提供 OOD 指标。接下来先启动 Grafana，再用 `monitoring.yml` 依次启动主机采集、GPU 采集和 Prometheus。Grafana 首次启动时暂时没有数据，等 Prometheus 抓取各目标后再验收图表。全程保持 Slurm 分区 `INACTIVE`。

## 1. 核对目标、网络和磁盘

在控制节点的 `ansible/` 目录检查 `inventory/hosts.yml` 和 `inventory/group_vars/all/monitoring.yml`。Prometheus 用 **inventory 主机名** 抓取远程目标。即使 Ansible 能通过 `ansible_host` 连接，控制节点也要能解析这些主机名。

| 安装位置 | 手工准备 | 剧本启动的服务及默认端口 |
| --- | --- | --- |
| `all`，含控制节点 | `/usr/local/bin/node_exporter` | `node_exporter`，9100 |
| `gpu_nodes` | 驱动、Docker、NVIDIA Container Toolkit、本地 DCGM 镜像、nvitop 独立环境 | `nvidia-dcgm-exporter`，9400 和 `nvitop-exporter`，5050 |
| `controllers` | Prometheus、同版 promtool 和 Grafana OSS 软件包 | `prometheus`，9090 和 `grafana-server`，3000 |
| `ood_servers` | 上一章安装的 OOD exporter | `ood.yml` 启动的 `ondemand_exporter`，9301 |

**先限制访问，再启动服务。** 多项服务监听所有网卡。只允许采集端访问 exporter，限制 Prometheus 的访问来源。Grafana 允许匿名 Viewer，能访问 3000 的人无需 OOD 密码就能查看仪表盘。门户菜单直接链接到 HTTP 的 3000 和 9090，门户的 HTTPS 与认证不覆盖这些地址。按[Prometheus 安全说明](https://prometheus.io/docs/operating/security/)和 [Grafana 匿名访问说明](https://grafana.com/docs/grafana/latest/setup-grafana/configure-access/configure-authentication/anonymous-auth/)核对实际可见范围。
{: .pg-warn }

在**控制节点**检查本机数据盘和前置服务。`/var/lib/prometheus` 使用本地文件系统。默认保留时间 `180d`、容量 `100GB`，先达到的限制先生效。按[存储说明](https://prometheus.io/docs/prometheus/latest/storage/)为预写日志、临时数据和系统服务预留额外空间。

```bash
findmnt -T /var/lib
df -h /var/lib
sacctmgr ping
sudo sshare -a
sudo sacct -S today
scontrol show config | grep MetricsType
for path in jobs nodes partitions scheduler; do
  curl -fsS "http://epic-cluster-controller-01:6817/metrics/$path" | sed -n '1,3p'
done
curl -fsS http://epic-cluster-controller-01:9301/metrics | sed -n '1,3p'
```

`MetricsType` 应为 `metrics/openmetrics`。四条 6817 路径由 `slurmctld` 直接提供，应能读到指标文本。若请求失败，先回到[调度配置](bootstrap-slurm.md)检查控制器配置和日志。新库中 `sacct` 可以没有作业，但不能报连接或权限错误。

## 2. 手工安装主机和控制端程序

以下命令适用于 Ubuntu amd64。在**每台主机**执行，先确认 `dpkg --print-architecture` 为 `amd64`，已安装 `ca-certificates`、`curl`、`tar` 和 `gzip`。从 [Prometheus 下载页](https://prometheus.io/download/)选择稳定版本，记录 `linux-amd64.tar.gz` 对应的 SHA-256。各节点使用同一版 node_exporter。Prometheus 和 node_exporter 分别选取自己的版本和摘要。

在同一 Bash 会话中定义以下函数。它按版本下载，校验通过后才把可执行文件安装到 `/usr/local/bin`。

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

按[计算节点环境安装](../developer/08-compute-node-environment.md#3-docker-软件源)第 3 至 5 节配置 Docker 和 NVIDIA Container Toolkit。首台机器没有基准机时，在配置好软件源后，用 `apt-cache policy` 逐项核对候选版本，按文中包名模拟安装，确认兼容后再安装并记录版本。

从 [NVIDIA 镜像仓库](https://catalog.ngc.nvidia.com/orgs/nvidia/teams/k8s/containers/dcgm-exporter)选取匹配驱动的版本，核实镜像摘要。各节点按同一摘要拉取，再加上 `monitoring_dcgm_exporter_image` 指定的本地标签。服务使用 `--pull never`，启动时会强制移除名为 `dcgm-exporter` 的旧容器，先确认同名容器没有其他用途。

```bash
nvidia-smi -L
sudo docker ps -a --filter name=dcgm-exporter
read -rp 'DCGM 镜像的 SHA-256（不带 sha256:）: ' digest
image="nvcr.io/nvidia/k8s/dcgm-exporter@sha256:${digest:?}"
sudo docker pull "$image" &&
  sudo docker tag "$image" nvcr.io/nvidia/k8s/dcgm-exporter:latest
sudo docker image inspect nvcr.io/nvidia/k8s/dcgm-exporter:latest | jq '.[0].RepoDigests'
sudo docker run --rm --pull never --gpus all --entrypoint nvidia-smi \
  nvcr.io/nvidia/k8s/dcgm-exporter:latest -L
```

宿主机与容器应列出相同的 GPU。当前 inventory 只为 A100 节点设置 `monitoring_dcgm_disable_startup_validation: true`。其他机器启动失败时，先检查驱动、容器设备和日志。

从 [nvitop-exporter 发布记录](https://pypi.org/project/nvitop-exporter/)选取兼容版本，在所有 GPU 节点安装相同版本。服务以 root 在 `system.slice` 下运行，保持虚拟环境由 root 管理。

```bash
sudo apt-get install python3-venv
read -rp 'nvitop-exporter 版本号: ' nvitop_version
sudo python3 -m venv /opt/nvitop-exporter
sudo /opt/nvitop-exporter/bin/python -m pip install "nvitop-exporter==${nvitop_version:?}"
sudo /opt/nvitop-exporter/bin/python -m pip check
/opt/nvitop-exporter/bin/nvitop-exporter --help
```

## 4. 在控制节点安装并启动 Grafana

按 [Grafana 的 Ubuntu 安装说明](https://grafana.com/docs/grafana/latest/setup-grafana/installation/debian/)添加稳定版软件源。若已有相同源，跳过添加步骤。先下载公钥，与[官方 APT 仓库公布的指纹](https://apt.grafana.com/)核对。

```bash
sudo apt-get install ca-certificates curl gnupg jq
tmpdir="$(mktemp -d)"
curl -fsSL https://apt.grafana.com/gpg-full.key -o "$tmpdir/grafana.asc"
gpg --show-keys --with-fingerprint "$tmpdir/grafana.asc"
```

确认公钥后安装软件源，查看 OSS 包的版本和依赖。

```bash
sudo install -d -m 0755 /etc/apt/keyrings
sudo install -m 0644 "$tmpdir/grafana.asc" /etc/apt/keyrings/grafana.asc
echo 'deb [signed-by=/etc/apt/keyrings/grafana.asc] https://apt.grafana.com stable main' |
  sudo tee /etc/apt/sources.list.d/grafana.list
sudo apt-get update
apt-cache policy grafana
sudo apt-get --simulate install grafana
```

确认安装计划后安装软件包。检查 `grafana` 组、服务单元及角色要求的程序路径。保持 3000 端口仅限管理访问，直到完成首次改密。

```bash
sudo apt-get install grafana
dpkg-query -W grafana
getent group grafana
systemctl cat grafana-server.service
test -x /usr/sbin/grafana-server
```

使用[控制节点上的部署函数](bootstrap-ansible.md)。两个监控剧本都不读取用户清单。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
type epic_playbook
epic_playbook playbooks/grafana.yml --syntax-check
epic_playbook playbooks/grafana.yml --list-hosts
epic_playbook playbooks/grafana.yml
systemctl is-active grafana-server
curl -fsS http://127.0.0.1:3000/api/health
```

等 `database` 返回 `ok`。新数据库在加载仓库配置后首次初始化时，管理用户名为 `administrator`。从管理工作站建立 SSH 隧道，在本机打开 `http://127.0.0.1:13000/login`，按[首次登录说明](https://grafana.com/docs/grafana/latest/setup-grafana/sign-in-to-grafana/)立即更换初始密码并单独保管。若数据库已初始化，先核对原管理账户和凭据。配置中的用户名不会重建已有账户。

```bash
ssh -N -L 127.0.0.1:13000:127.0.0.1:3000 administrator@epic-cluster-controller-01
```

## 5. 启动采集和 Prometheus

在**控制节点**原部署终端检查 `monitoring_slurm_accounting_start_time`。仓库以 `2026-08-01T00:00:00` 为累计统计起点。首次部署时核对它是否覆盖需要的记账区间，运行后保持固定，以免累计指标重置。

```bash
epic_playbook playbooks/monitoring.yml --syntax-check
epic_playbook playbooks/monitoring.yml --list-hosts
epic_playbook playbooks/monitoring.yml
/usr/local/bin/promtool check config /etc/prometheus/prometheus.yml
systemctl is-active node_exporter prometheus
curl -fsS http://127.0.0.1:9090/-/ready
```

确认所有目标主机的 `failed` 和 `unreachable` 均为零。角色创建 `node_exporter` 和 `prometheus` 系统账户，安装服务单元、采集配置和两个报表定时器。主机或 GPU 采集失败可能让剧本提前中止，修复后重跑。最后的 `ready` 只说明 Prometheus 已能接受请求。

## 6. 验收数据

在控制节点查询[实际采集目标](https://prometheus.io/docs/prometheus/latest/querying/api/)，逐行核对任务、主机、状态、最后抓取时间和错误。首次检查要给最慢的调度器目标留出 5 分钟。

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active' |
  jq -r '.data.activeTargets[] |
    [.labels.job, .labels.instance, .health, .lastScrape, .lastError] | @tsv' | sort
```

| 抓取周期 | 应出现的目标 |
| --- | --- |
| 10 秒 | 每台主机一个 `node`，每台 GPU 节点各一个 `dcgm` 和 `nvitop` |
| 30 秒 | 本机 `prometheus` 和 `grafana` |
| 2 分钟 | `open-ondemand`，以及 `slurm-jobs`、`slurm-nodes`、`slurm-partitions` |
| 5 分钟 | `slurm-scheduler` |

本指南的一台控制节点和三台 GPU 节点共应列出 17 个目标。每行都应为 `up` 且时间持续更新。缺行先查 inventory 和 `/etc/prometheus/prometheus.yml`。状态为 `down` 时，从控制节点访问对应抓取地址，再到目标主机查服务和日志，参见[监控故障排查](../troubleshooting/11-monitoring-target.md)。

报表通过控制节点的 node_exporter 发布，没有单独的抓取目标。再核对两个定时器和最近成功时间。

```bash
systemctl is-active epic-slurm-usage-collector.timer epic-slurm-accounting-collector.timer
date +%s
curl -fsS http://127.0.0.1:9100/metrics |
  grep -E '^(node_textfile_scrape_error |epic_slurm_(usage|accounting)_collector_last_success_unixtime)'
```

`node_textfile_scrape_error` 应为 0。用量和记账的 Unix 时间戳应分别约每 2 分钟、10 分钟推进。若有旧样本但时间不变，检查 `/var/lib/node_exporter/textfile_collector/` 中的 `slurm_usage.prom` 和 `slurm_accounting.prom`，再查 `sudo journalctl -u epic-slurm-usage-collector -u epic-slurm-accounting-collector -b`。采集失败会保留上次文件。

最后在 Grafana 的 **EPIC Operations** 文件夹打开 **Cluster Overview** 和 **Cluster Availability**，对照同一主机的 CPU 和 GPU 数据。若整页没有数据，检查 `/etc/grafana/provisioning/datasources/prometheus.yml` 中的 `epic-prometheus` 是否指向 `http://127.0.0.1:9090`，并查看 `sudo journalctl -u grafana-server -b`。新库可以没有历史作业图线，待[最终验收](bootstrap-acceptance.md)完成短作业并经过采集周期后，再复查报表。
