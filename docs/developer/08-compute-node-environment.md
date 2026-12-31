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
sudo apt-get update
sudo apt-get install sudo openssh-server python3 python3-yaml acl rsync quota
sudo apt-get install ca-certificates curl gnupg build-essential
sudo systemctl enable --now ssh
sudo systemctl is-active ssh
```

SSH 服务应显示 `active`。

<a id="gpu-driver"></a>

### 1.1 在新机装显卡驱动

按[节点维护页](12-node-maintenance.md)输入内核模块和驱动的包名，安装后重启新机。

```bash
read -rp '内核模块包全名（linux-modules-nvidia- 开头）：' module_pkg
read -rp '驱动包全名（nvidia-driver- 开头）：' driver_pkg
sudo apt-get install "${module_pkg:?}" "${driver_pkg:?}" && sudo reboot
```

重新登录，输出应列出实际显卡和驱动版本。

```bash
nvidia-smi --query-gpu=name,uuid,driver_version,memory.total --format=csv
```

<a id="cuda-toolkit"></a>

### 1.2 在新机安装 CUDA 工具包

添加 [NVIDIA 软件源](https://docs.nvidia.com/cuda/cuda-installation-guide-linux/)，输入目标版本，例如 `13.5`。

```bash
. /etc/os-release
cuda_repo="https://developer.download.nvidia.com/compute/cuda/repos/ubuntu${VERSION_ID//./}/x86_64"
tmpdir=$(mktemp -d) &&
  curl -fSL "${cuda_repo:?}/cuda-keyring_1.1-1_all.deb" -o "$tmpdir/cuda-keyring.deb" &&
  sudo dpkg -i "$tmpdir/cuda-keyring.deb"
sudo apt-get update
read -rp '目标 CUDA 版本（主版本.次版本）：' cuda_version
cuda_pkg="cuda-toolkit-${cuda_version/./-}"
cuda_dir="/usr/local/cuda-${cuda_version:?}"
sudo apt-get install "${cuda_pkg:?}"
"${cuda_dir:?}/bin/nvcc" --version
```

`release` 后应显示指定版本。

<a id="slurm-packages"></a>

## 2. 安装 Slurm 执行端和 MUNGE

**控制节点**　获取 Slurm 版本及服务账号的 UID、GID。

```bash
scontrol show config | grep SLURM_VERSION
id slurm
```

**新机**　用相同编号创建服务账号。

```bash
read -rp '控制节点的 slurm UID: ' slurm_uid
read -rp '控制节点的 slurm GID: ' slurm_gid
sudo groupadd --system --gid "$slurm_gid" slurm
sudo useradd --system --uid "$slurm_uid" --gid slurm --no-create-home \
  --home-dir /var/lib/slurm --shell /usr/sbin/nologin slurm
id slurm
```

安装与控制节点同分支的 Slurm。Ubuntu 24.04 节点使用[集群的 25.11 软件源](../other/bootstrap-slurm.md#slurm-repo)。配置由后续剧本下发。

```bash
packages=(slurmd slurm-client slurm-wlm-basic-plugins munge)
sudo apt-get update
sudo apt-get install "${packages[@]}"
sudo install -d -o slurm -g slurm -m 0755 /var/log/slurm
sudo install -d -o root -g root -m 0755 /var/lib/slurm/slurmd
sudo systemctl enable slurmd
slurmd -V
munge --version
```

版本符合目标后，回到[新增计算节点](07-add-node-checklist.md#record-hardware)获取硬件参数。

<a id="after-access"></a>

### MUNGE 联调

**控制节点**　在[配置免密登录](07-add-node-checklist.md#verify-ssh)的终端将集群密钥传给新机并启用 MUNGE。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible "$node" \
  -m ansible.builtin.copy \
  -a 'src=/etc/munge/munge.key dest=/etc/munge/munge.key owner=munge group=munge mode=0400'
sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible "$node" \
  -m ansible.builtin.systemd_service -a 'name=munge enabled=true state=restarted'
```

双向验证，两次解码都应显示 `STATUS: Success`。

```bash
munge -n | sudo -H ssh -i /home/administrator/.ssh/id_ed25519 "administrator@$node" unmunge
sudo -H ssh -i /home/administrator/.ssh/id_ed25519 "administrator@$node" munge -n | unmunge
```

<a id="3-docker-软件源"></a>

## 3. 安装 Docker

**新机**　添加 Docker 软件源，安装并启动 Docker。

```bash
sudo install -d -m 0755 /etc/apt/keyrings
tmpdir=$(mktemp -d)
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o "$tmpdir/docker.asc"
sudo install -m 0644 "$tmpdir/docker.asc" /etc/apt/keyrings/docker.asc
. /etc/os-release
sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: ${VERSION_CODENAME:?}
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
```

```bash
sudo apt-get update
docker_pkgs=(docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin)
sudo apt-get install "${docker_pkgs[@]}"
sudo systemctl enable --now docker
sudo systemctl is-active docker
```

服务应显示 `active`。

<a id="container-tools"></a>

## 4. NVIDIA Container Toolkit

安装 NVIDIA 容器工具并为 Docker 启用 GPU 支持。

```bash
tmpdir=$(mktemp -d)
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey -o "$tmpdir/nvidia.asc"
sudo install -d -m 0755 /etc/apt/keyrings
sudo install -m 0644 "$tmpdir/nvidia.asc" /etc/apt/keyrings/nvidia-container.asc
echo 'deb [signed-by=/etc/apt/keyrings/nvidia-container.asc] https://nvidia.github.io/libnvidia-container/stable/deb/$(ARCH) /' |
  sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list
sudo apt-get update
gpu_pkgs=(nvidia-container-toolkit nvidia-container-toolkit-base libnvidia-container-tools libnvidia-container1)
sudo apt-get install "${gpu_pkgs[@]}"
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
sudo systemctl is-active docker
```

Docker 重启后应显示 `active`。

<a id="gpu-metrics"></a>

## 5. DCGM Exporter 镜像

在已有 GPU 节点上获取镜像摘要。

```bash
sudo docker image inspect nvcr.io/nvidia/k8s/dcgm-exporter:latest |
  jq -r '.[0].RepoDigests[]'
```

在新机上输入 `sha256:` 后面的摘要，拉取镜像并设置监控剧本使用的标签。

```bash
read -rp 'DCGM 镜像摘要（不带 sha256:）: ' digest
image="nvcr.io/nvidia/k8s/dcgm-exporter@sha256:${digest:?}"
tag=nvcr.io/nvidia/k8s/dcgm-exporter:latest
sudo docker pull "$image" && sudo docker tag "$image" "$tag"
sudo docker run --rm --pull never --gpus all --entrypoint nvidia-smi "$tag" -L
```

容器应列出新机上的全部 GPU。

<a id="metrics-tools"></a>

## 6. 安装监控采集程序

按[监控安装第 2 节](../other/bootstrap-monitoring.md#2-手工安装主机和控制端程序)安装 `node_exporter`，执行到 `install_epic_metrics_binary node_exporter` 为止。

用集群指定的版本安装 `nvitop-exporter`。最后一条命令应显示帮助信息。

```bash
sudo apt-get install python3-venv jq
read -rp 'nvitop-exporter 版本号: ' nvitop_version
sudo python3 -m venv /opt/nvitop-exporter
sudo /opt/nvitop-exporter/bin/python -m pip install "nvitop-exporter==${nvitop_version:?}"
/opt/nvitop-exporter/bin/nvitop-exporter --help
```

## 7. OOD Interactive Apps 运行时

按集群使用的版本安装以下程序。

```bash
sudo apt-get install nfs-common openssl jq curl python3-venv ttyd
```

### 7.1 JupyterLab 和 TensorBoard

```bash
read -rp 'JupyterLab 版本号: ' JUPYTERLAB_VERSION
read -rp 'TensorBoard 版本号: ' TENSORBOARD_VERSION
sudo python3 -m venv /opt/jupyterlab
sudo /opt/jupyterlab/bin/python -m pip install "jupyterlab==${JUPYTERLAB_VERSION:?}"
sudo python3 -m venv /opt/tensorboard
sudo /opt/tensorboard/bin/python -m pip install "tensorboard==${TENSORBOARD_VERSION:?}"
```

### 7.2 Code Server

```bash
tmpdir="$(mktemp -d)"
read -rp 'code-server 版本号（不带 v）: ' CODE_SERVER_VERSION
curl -fsSL https://code-server.dev/install.sh -o "$tmpdir/install.sh" &&
  sudo sh "$tmpdir/install.sh" --method=standalone --prefix=/usr/local \
    --version "${CODE_SERVER_VERSION:?}"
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
