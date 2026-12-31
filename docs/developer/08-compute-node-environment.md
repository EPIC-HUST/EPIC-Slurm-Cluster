---
layout: default
title: 计算节点环境安装
parent: 系统运维
nav_order: 4
---

# 计算节点环境安装

先对照[各节点维护状态](12-node-maintenance.md)选择基准机。两台 4070 的显卡型号相同，驱动安装渠道和系统 CUDA 环境不同。下文保留 24.04 的安装记录，不能直接把 Noble 的包和源用于 26.04。

把一台 Ubuntu 24.04 Noble、amd64 的 GPU 服务器接入集群前，需要先装好调度、容器、监控和网页应用运行时。完成本页后，再回到[新增计算节点](07-add-node-checklist.md#3-仓库声明)声明资源。Ansible 会下发配置、安装服务单元并检查运行时，缺少软件时不会自动补装。

以下示例来自 `epic-cluster-compute-rtx4070-02` 的安装记录。以已验收的同类机器为基准，例如 `epic-cluster-compute-rtx4070-01`。标有**基准机**的命令只查询版本，其余命令由超级管理员在**新机**的 Bash 中执行。若是重装或升级，先[暂停接单并等任务结束](05-operations.md#slurm-和节点)。

**记录版本再安装。** 示例版本、PPA 和镜像标签来自当时的环境。若基准版本已变、软件源缺包，或模拟安装会删除无关包、替换驱动或内核，先停止，核对来源和兼容性。不要默认改装最新版。
{: .pg-warn }

## 1. 基础系统与网络

```bash
cat /etc/os-release
dpkg --print-architecture
hostnamectl
timedatectl
ip -4 address
ip route
resolvectl status
```

按[网络与静态地址规划](11-network-address-plan.md#地址分配)核对固定租约。主机使用 DHCP，内网掩码为 `/24`，默认网关 `192.168.77.251`，DNS 为 `8.8.8.8`、`114.114.114.114`。旧安装笔记对二号机的地址与后来的分配表有冲突，不能直接复制旧 IP 或 MAC。

```bash
getent hosts epic-cluster-controller-01
ping -c 3 192.168.77.251
ping -c 3 8.8.8.8
resolvectl query download.docker.com
resolvectl query nvcr.io
```

先确认控制节点能反向解析并连接这台机器，时间同步正常。只有公共域名无法解析时先查 DNS。能解析但软件源不可达时，检查 HTTPS 和控制节点的出口转发。部分网络会限制 ICMP，单独一次 ping 失败无法判断软件源是否可用。

## 2. Slurm 25.11 和 MUNGE

在**基准机**查询包版本，对照控制节点的 Slurm 版本。

```bash
dpkg-query -W -f='${Package}=${Version}\n' \
  slurmd slurm-client slurm-wlm-basic-plugins munge libmunge2
```

旧记录中 Noble 默认源为 Slurm 23.11，集群通过 Ubuntu HPC PPA 安装 25.11。下面保留那次验证过的包版本。确认软件源获准使用后，先在新机查候选版本，只有与基准机一致才照用示例。

```bash
sudo add-apt-repository ppa:ubuntu-hpc/slurm-wlm-25.11
sudo apt-get update
apt-cache policy slurmd slurm-client slurm-wlm-basic-plugins munge libmunge2
```

先模拟依赖变化。

```bash
sudo apt-get --simulate install \
  slurmd=25.11.4-1ppa1 \
  slurm-client=25.11.4-1ppa1 \
  slurm-wlm-basic-plugins=25.11.4-1ppa1 \
  munge=0.5.15-4build1 \
  libmunge2=0.5.15-4build1
```

确认没有引入 `slurmctld`、`slurmdbd` 或删除无关软件，再按相同版本安装。

```bash
sudo apt-get install \
  slurmd=25.11.4-1ppa1 \
  slurm-client=25.11.4-1ppa1 \
  slurm-wlm-basic-plugins=25.11.4-1ppa1 \
  munge=0.5.15-4build1 \
  libmunge2=0.5.15-4build1
```

计算节点无需 `slurm-wlm` 元包。确认版本并设置 `slurmd` 开机启动。此处不要手工启动尚无集群配置的守护进程。

```bash
slurmd -V
slurmd -C
munge --version
sudo systemctl enable slurmd
```

通过受保护的渠道把控制节点现有的 `/etc/munge/munge.key` 安装到新机同一路径，属主 `munge:munge`，权限 `0400`。及时清除临时副本。不要把密钥写入仓库、终端输出或工单。若安装包已自动启动 MUNGE，替换密钥后也要重启，让进程加载新密钥。

```bash
sudo stat -c '%U:%G %a %n' /etc/munge/munge.key
sudo systemctl enable munge
sudo systemctl restart munge
munge -n | unmunge
```

本机解码成功只能证明本机服务正常。若已允许从新机 SSH 到控制节点，可用下列命令交叉解码。否则在有相应权限的一端反向测试。预期均显示 `STATUS: Success`，失败先核对系统时间、密钥来源和服务日志。

```bash
munge -n | ssh administrator@epic-cluster-controller-01 unmunge
ssh administrator@epic-cluster-controller-01 munge -n | unmunge
```

## 3. Docker 软件源

先在**基准机**记录五个包的准确版本。

```bash
dpkg-query -W -f='${Package}=${Version}\n' docker-ce docker-ce-cli \
  containerd.io docker-buildx-plugin docker-compose-plugin
```

在新机检查已有的软件源，避免重复配置。需要新建时，按 [Docker 的 Ubuntu 安装说明](https://docs.docker.com/engine/install/ubuntu/)获取签名密钥。先把公钥下载到私有临时目录，与可信记录核对指纹后再安装。

```bash
tmpdir="$(mktemp -d)"
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o "$tmpdir/docker.asc"
gpg --show-keys --with-fingerprint "$tmpdir/docker.asc"
```

```bash
sudo install -d -m 0755 /etc/apt/keyrings
sudo install -m 0644 "$tmpdir/docker.asc" /etc/apt/keyrings/docker.asc
```

旧部署在 `/etc/apt/sources.list.d/docker.list` 中使用以下条目。若已有等效的 `.sources` 文件，保留一份即可。

```text
deb [arch=amd64 signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu noble stable
```

```bash
sudo apt-get update
apt-cache policy docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

把基准机输出的五个 `包名=版本` 逐项传给 `sudo apt-get --simulate install`。核对结果后，去掉 `--simulate` 安装。执行 `docker --version` 和 `sudo systemctl is-active docker`，确认版本一致、服务正常。普通用户无需加入 `docker` 组。

## 4. NVIDIA Container Toolkit

先在主机执行 `nvidia-smi`。如果驱动无法识别实际设备，请先修复驱动。容器运行时不能解决主机驱动问题。

在**基准机**记录以下四个包的版本。

```bash
dpkg-query -W -f='${Package}=${Version}\n' \
  nvidia-container-toolkit nvidia-container-toolkit-base \
  libnvidia-container-tools libnvidia-container1
```

在新机按 [NVIDIA 安装说明](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html)核对软件源。需新建时，按以下命令获取签名密钥。仍需先核实指纹，再安装公钥。

```bash
tmpdir="$(mktemp -d)"
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey \
  -o "$tmpdir/nvidia-container-toolkit-key.asc"
gpg --show-keys --with-fingerprint "$tmpdir/nvidia-container-toolkit-key.asc"
```

```bash
gpg --dearmor --output "$tmpdir/nvidia-container-toolkit-keyring.gpg" \
  "$tmpdir/nvidia-container-toolkit-key.asc"
sudo install -m 0644 "$tmpdir/nvidia-container-toolkit-keyring.gpg" \
  /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
```

旧部署在 `/etc/apt/sources.list.d/nvidia-container-toolkit.list` 中使用以下条目。保留字面量 `$(ARCH)`，不要让 Shell 展开。

```text
deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://nvidia.github.io/libnvidia-container/stable/deb/$(ARCH) /
```

运行 `sudo apt-get update` 后，用基准机的四个 `包名=版本` 先模拟再安装。备份已有的 Docker 配置，确认没有运行中的容器依赖当前服务。配置 runtime 后会重启 Docker。

```bash
nvidia-ctk --version
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
sudo systemctl is-active docker
```

## 5. DCGM Exporter 镜像

`monitoring_dcgm_exporter_image` 指向 `nvcr.io/nvidia/k8s/dcgm-exporter:latest`。服务启动使用 `--pull never`，只读本地镜像。为了在不同节点上运行同一份镜像，先在**基准机**查询 digest。

{% raw %}
```bash
sudo docker image inspect \
  --format='{{index .RepoDigests 0}}' \
  nvcr.io/nvidia/k8s/dcgm-exporter:latest
```
{% endraw %}

确认输出是所需仓库的完整 digest。若 `RepoDigests` 为空或含多个仓库，先核实镜像来源。用确认的摘要替换下方两处 `DIGEST_HERE`，在新机上拉取并添加服务要求的本地标签。

```bash
sudo docker pull \
  nvcr.io/nvidia/k8s/dcgm-exporter@sha256:DIGEST_HERE
sudo docker tag \
  nvcr.io/nvidia/k8s/dcgm-exporter@sha256:DIGEST_HERE \
  nvcr.io/nvidia/k8s/dcgm-exporter:latest
```

用一次性容器检查设备。输出应与主机的 `nvidia-smi -L` 一致。

```bash
sudo docker run --rm --pull never \
  --gpus all \
  --entrypoint nvidia-smi \
  nvcr.io/nvidia/k8s/dcgm-exporter:latest \
  -L
```

如果容器看不到 GPU，分别检查主机驱动、Docker runtime 和镜像版本。验证容器退出后即删除，常驻的 DCGM Exporter 由监控剧本维护。

## 6. Exporter 文件和运行目录

从已核验的安装来源准备与基准机同版本的 `node_exporter` 和 `nvitop-exporter`。把二进制和独立运行环境放到监控剧本检查的路径。用以下命令检查可执行权限、镜像和 Slurm 工作目录。

```bash
test -x /usr/local/bin/node_exporter
test -x /opt/nvitop-exporter/bin/nvitop-exporter
sudo docker image inspect nvcr.io/nvidia/k8s/dcgm-exporter:latest
sudo stat -c '%U:%G %a %n' /var/log/slurm /var/lib/slurm/slurmd
df -h /var/log/slurm /var/lib/slurm/slurmd
```

逐条核对返回状态。目录缺失时，先在基准机核对属主、组和权限，再在新机创建。不要复制基准机的 spool 内容。

## 7. OOD Interactive Apps 运行时

`ood.yml` 把应用发布到控制节点。Slurm 在计算节点实际启动 JupyterLab、Code Server、ttyd 和 TensorBoard，每台计算节点都要提供四个稳定入口。网页 VS Code 使用 [code-server](https://github.com/coder/code-server)，不能借用个人 Remote-SSH 的 `~/.vscode-server`。

在**基准机**执行以下命令。code-server 的版本输出可能包含提交号，下方只取第一列。

```bash
TTYD_VERSION="$(dpkg-query -W -f='${Version}' ttyd)"
JUPYTERLAB_VERSION="$(/opt/jupyterlab/bin/python -m pip show jupyterlab | awk '/^Version:/ {print $2}')"
TENSORBOARD_VERSION="$(/opt/tensorboard/bin/python -m pip show tensorboard | awk '/^Version:/ {print $2}')"
CODE_SERVER_VERSION="$(/usr/local/bin/code-server --version | awk 'NR==1 {print $1}')"
printf '%s\n' \
  "ttyd=${TTYD_VERSION}" \
  "jupyterlab=${JUPYTERLAB_VERSION}" \
  "tensorboard=${TENSORBOARD_VERSION}" \
  "code-server=${CODE_SERVER_VERSION}"
```

记录结果，在新机把四个版本号分别赋给 `TTYD_VERSION`、`JUPYTERLAB_VERSION`、`TENSORBOARD_VERSION` 和 `CODE_SERVER_VERSION`。不要把空值或提交号代入安装命令。

```bash
sudo apt-get update
sudo apt-get --simulate install \
  nfs-common openssl jq curl python3-venv "ttyd=${TTYD_VERSION:?}"
```

确认依赖后，执行 `sudo apt-get install nfs-common openssl jq curl python3-venv "ttyd=${TTYD_VERSION:?}"`。

### 7.1 JupyterLab 和 TensorBoard

新机上分别创建系统虚拟环境，避免依赖用户的 Conda 环境。升级时先在隔离的测试节点验证版本和依赖。

```bash
sudo python3 -m venv /opt/jupyterlab
sudo /opt/jupyterlab/bin/pip install --upgrade pip \
  "jupyterlab==${JUPYTERLAB_VERSION:?}"

sudo python3 -m venv /opt/tensorboard
sudo /opt/tensorboard/bin/pip install --upgrade pip \
  "tensorboard==${TENSORBOARD_VERSION:?}"
```

### 7.2 Code Server

沿用已验收的 standalone 安装方式。下载一份安装脚本，检查来源和内容，再对同一份脚本执行 dry run。

```bash
tmpdir="$(mktemp -d)"
curl -fsSL https://code-server.dev/install.sh -o "$tmpdir/install.sh"
less "$tmpdir/install.sh"
sh "$tmpdir/install.sh" --dry-run --method=standalone --prefix=/usr/local \
  --version "${CODE_SERVER_VERSION:?}"
```

确认版本、下载地址和安装目录符合预期后再执行。保存安装输出，确认应用只引用稳定入口。

```bash
sudo sh "$tmpdir/install.sh" --method=standalone --prefix=/usr/local \
  --version "${CODE_SERVER_VERSION:?}"
```

### 7.3 运行时验收与版本记录

```bash
test -x /usr/local/bin/code-server
test -x /usr/bin/ttyd
test -x /opt/jupyterlab/bin/jupyter-lab
test -x /opt/tensorboard/bin/tensorboard

/usr/local/bin/code-server --version
/usr/bin/ttyd --version
/opt/jupyterlab/bin/jupyter-lab --version
/opt/tensorboard/bin/tensorboard --version
```

把版本和来源写入变更记录。`ood_compute` 检查 `inventory/group_vars/all/ood.yml` 中列出的路径，任何一项缺失或不可执行都会中断该节点的配置。修复入口后，还要用测试账号从网页启动应用。

## 8. Ansible 前验收

回到新机逐项复核。下列命令只做检查，容器退出后自动删除。

```bash
hostnamectl
timedatectl
getent hosts epic-cluster-controller-01
ping -c 3 192.168.77.251
slurmd -V
munge --version
munge -n | unmunge
nvidia-smi
docker --version
nvidia-ctk --version
sudo docker run --rm --pull never \
  --gpus all \
  --entrypoint nvidia-smi \
  nvcr.io/nvidia/k8s/dcgm-exporter:latest \
  -L
test -x /usr/local/bin/node_exporter
test -x /opt/nvitop-exporter/bin/nvitop-exporter
test -x /usr/local/bin/code-server
test -x /usr/bin/ttyd
test -x /opt/jupyterlab/bin/jupyter-lab
test -x /opt/tensorboard/bin/tensorboard
```

若有失败，按对应章节修复后复查。通过时，MUNGE 和 Docker 应已运行。记录主机名、硬件、版本、镜像 digest 和存储情况，然后回到[分阶段部署](07-add-node-checklist.md#4-分阶段部署)。Slurm、监控和 OOD 剧本分别负责最终配置与服务验收。
