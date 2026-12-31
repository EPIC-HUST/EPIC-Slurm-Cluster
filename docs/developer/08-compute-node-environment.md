---
layout: default
title: 计算节点环境安装
parent: 超级管理员
nav_order: 10
---

# 计算节点环境安装

命令适用于 Ubuntu amd64，在新机上用 `administrator` 执行。新增节点先做第 1、2 节。管理员 SSH 开通后，从 [MUNGE 联调](#after-access)继续。

<a id="base-system"></a>

## 1. 安装基础软件

```bash
sudo apt update
sudo apt install openssh-server python3 python3-yaml acl rsync quota ca-certificates curl build-essential
sudo systemctl enable --now ssh
systemctl is-active ssh
```

SSH 服务应显示 `active`。

<a id="gpu-driver"></a>

### 1.1 在新机装显卡驱动

在新机上安装 Ubuntu 推荐的计算用驱动。

```bash
sudo apt install ubuntu-drivers-common
sudo ubuntu-drivers install --gpgpu
```

使用 3090 节点的 `595-server` 驱动时，执行 `sudo apt install nvidia-utils-595-server` 安装 `nvidia-smi`。

执行 `sudo reboot` 重启。重新登录后查看显卡型号和驱动版本。

```bash
nvidia-smi
```

<a id="cuda-toolkit"></a>

### 1.2 在新机安装 CUDA 工具包

在 [NVIDIA 官网](https://developer.nvidia.com/cuda-downloads)选择与计算节点匹配的系统和架构，按页面说明安装 CUDA Toolkit。

安装后，在计算节点上为所有用户配置 `PATH`。以下以 CUDA 13.5 为例，按实际安装路径修改。

```bash
echo 'export PATH=/usr/local/cuda-13.5/bin:$PATH' | sudo tee /etc/profile.d/cuda.sh
source /etc/profile.d/cuda.sh
```

查看 CUDA Toolkit 版本。

```bash
nvcc --version
```

<a id="slurm-packages"></a>

## 2. 安装 Slurm 执行端和 MUNGE

**控制节点**　查看 `slurm` 用户的编号（UID）和组编号（GID）。

```bash
id slurm
```

**新机**　用相同的编号创建 `slurm` 用户和组。下面以 UID 为 `980`、GID 为 `981` 为例，按上一步的结果替换。

```bash
sudo groupadd --system --gid 981 slurm
sudo useradd --system --uid 980 --gid slurm --home-dir /var/lib/slurm --shell /usr/sbin/nologin slurm
id slurm
```

新机的 UID 和 GID 应与控制节点一致。

集群使用 Slurm `25.11.x`，各节点的补丁版本可以不同。

- **Ubuntu 26.04（RTX3090-01）**　直接使用 Ubuntu 官方软件源，执行下方安装命令。
- **Ubuntu 24.04**　先[添加 Ubuntu HPC 的 Slurm 25.11 软件源](../other/bootstrap-slurm.md#slurm-repo)，再执行下方安装命令。

```bash
sudo apt update
sudo apt install slurmd slurm-client slurm-wlm-basic-plugins munge
sudo install -d -o slurm -g slurm /var/log/slurm
sudo install -d /etc/slurm /var/lib/slurm/slurmd
sudo systemctl enable slurmd
slurmd -V
munge --version
```

`slurmd -V` 应显示 `slurm 25.11.x`。回到[新增计算节点](07-add-node-checklist.md#record-hardware)获取硬件参数。

<a id="after-access"></a>

### MUNGE 联调

**控制节点 · administrator**　[配置免密登录](07-add-node-checklist.md#verify-ssh)后，将示例主机名换成新机名，分发集群密钥并启动 MUNGE。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
sudo ansible epic-cluster-compute-example-01 -m copy \
  -a 'src=/etc/munge/munge.key dest=/etc/munge/munge.key owner=munge group=munge mode=0400'
sudo ansible epic-cluster-compute-example-01 -m systemd -a 'name=munge enabled=true state=restarted'
```

在控制节点验证两台机器能互相识别 MUNGE 凭证。两条命令都应显示 `STATUS: Success`。

```bash
munge -n | ssh administrator@epic-cluster-compute-example-01 unmunge
ssh administrator@epic-cluster-compute-example-01 munge -n | unmunge
```

<a id="3-docker-软件源"></a>

## 3. 安装 Docker

**新机**　添加 Docker 软件源，安装并启动 Docker。

```bash
sudo install -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
. /etc/os-release
sudo tee /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $VERSION_CODENAME
Components: stable
Architectures: amd64
Signed-By: /etc/apt/keyrings/docker.asc
EOF
sudo apt update
sudo apt install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
systemctl is-active docker
```

服务应显示 `active`。

<a id="container-tools"></a>

## 4. NVIDIA Container Toolkit

安装 NVIDIA 容器工具并为 Docker 启用 GPU 支持。

```bash
sudo curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey -o /etc/apt/keyrings/nvidia-container.asc
echo 'deb [signed-by=/etc/apt/keyrings/nvidia-container.asc] https://nvidia.github.io/libnvidia-container/stable/deb/$(ARCH) /' |
  sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list
sudo apt update
sudo apt install nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
systemctl is-active docker
```

Docker 重启后应显示 `active`。

<a id="gpu-metrics"></a>

## 5. DCGM Exporter 镜像

**已有 GPU 节点**　查看集群使用的镜像地址。首次部署直接从 [NVIDIA 镜像仓库](https://catalog.ngc.nvidia.com/orgs/nvidia/teams/k8s/containers/dcgm-exporter)选取兼容的镜像地址，跳过查询。

{% raw %}
```bash
sudo docker image inspect --format='{{index .RepoDigests 0}}' nvcr.io/nvidia/k8s/dcgm-exporter:latest
```
{% endraw %}

**新机**　将下面两处 `镜像地址` 换成上一步取得的完整地址。

```bash
sudo docker pull 镜像地址
sudo docker tag 镜像地址 nvcr.io/nvidia/k8s/dcgm-exporter:latest
sudo docker run --rm --gpus all --entrypoint nvidia-smi nvcr.io/nvidia/k8s/dcgm-exporter:latest -L
```

容器应列出新机上的全部 GPU。

<a id="metrics-tools"></a>

## 6. 安装监控采集程序

在新机上按[安装 node_exporter](../other/bootstrap-monitoring.md#node-exporter)操作。

<a id="nvitop"></a>

### 安装 nvitop-exporter

将 `X.Y.Z` 换成集群使用的 [nvitop-exporter](https://pypi.org/project/nvitop-exporter/) 版本号。最后一条命令应显示帮助信息。

```bash
sudo apt install python3-venv jq
sudo python3 -m venv /opt/nvitop-exporter
sudo /opt/nvitop-exporter/bin/pip install nvitop-exporter==X.Y.Z
/opt/nvitop-exporter/bin/nvitop-exporter --help
```

## 7. OOD Interactive Apps 运行时

在新机上安装网页应用依赖。将各命令中的 `X.Y.Z` 换成集群对应软件的版本号。

```bash
sudo apt install nfs-common openssl jq curl python3-venv ttyd
```

### 7.1 JupyterLab 和 TensorBoard

```bash
sudo python3 -m venv /opt/jupyterlab
sudo /opt/jupyterlab/bin/pip install jupyterlab==X.Y.Z
sudo python3 -m venv /opt/tensorboard
sudo /opt/tensorboard/bin/pip install tensorboard==X.Y.Z
```

### 7.2 Code Server

```bash
curl -fsSL https://code-server.dev/install.sh -o code-server-install.sh
sudo sh code-server-install.sh --method=standalone --prefix=/usr/local --version X.Y.Z
```

<a id="runtime-check"></a>

### 7.3 确认安装版本

```bash
/usr/local/bin/code-server --version
/usr/bin/ttyd --version
/opt/jupyterlab/bin/jupyter-lab --version
/opt/tensorboard/bin/tensorboard --version
```

四个程序都应输出版本号。新增节点接下来执行[分阶段部署](07-add-node-checklist.md#4-分阶段部署)。
