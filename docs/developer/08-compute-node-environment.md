---
layout: default
title: 计算节点环境安装
parent: 系统运维
nav_order: 4
---

# 计算节点环境安装

从[各节点维护状态](12-node-maintenance.md)打开目标服务器的维护页。核对主机名、业务 IP、系统和内核、驱动来源及目标 CUDA 版本。维护页列出的候选包，要在新机上查到可用版本并通过安装预演后再用。

| 什么时候来 | 这一趟做到哪里 |
| --- | --- |
| 第一次，尚未登记 | 在新机控制台完成基础环境、驱动、CUDA 和 Slurm 软件包安装，回到[记录硬件和 SSH 指纹](07-add-node-checklist.md#record-hardware)。 |
| 第二次，管理 SSH 和 hosts 已就绪 | 从[同步 MUNGE](#after-access)开始，完成容器、监控和网页应用检查，再回到[分阶段部署](07-add-node-checklist.md#4-分阶段部署)。 |

除标有**控制节点**或**基准机**的命令外，均在**新机**的 Bash 中用 `administrator` 执行。基准机指已经验收、与新机用途相近的计算节点。每段通过再继续，`--simulate` 只预演。若有在跑的任务，先[暂停接单](05-operations.md#slurm-和节点)，等任务结束后再维护。

## 1. 基础系统与网络

先确认能用 `sudo`。若最小化系统还没有 `sudo`，在新机本地 root 控制台运行 `apt-get install sudo`，执行 `usermod -aG sudo administrator` 后重新登录管理员账号。

```bash
cat /etc/os-release
dpkg --print-architecture
uname -r
hostname -s
timedatectl show -p NTPSynchronized
ip -4 -br address
ip route show default
getent hosts developer.download.nvidia.com
df -h / /usr/local /var
sudo apt-get update
```

业务地址、掩码和默认网关应与维护页和[地址规划](11-network-address-plan.md#地址分配)一致，时间同步为 `yes`。下载失败先查 DNS、网关和 HTTPS 出口。此时还不要求控制节点的主机名能解析。以下步骤适用 Ubuntu，按实际发行版、架构和内核选包。安装后 SSH 服务应返回 `active`。

```bash
sudo apt-get install sudo openssh-server python3 python3-yaml acl rsync quota
sudo systemctl enable --now ssh
sudo systemctl is-active ssh
sudo apt-get install ca-certificates curl gnupg build-essential pciutils mokutil ubuntu-drivers-common
lspci | grep -i nvidia
ubuntu-drivers devices
mokutil --sb-state
dpkg -l | grep -E 'nvidia-driver|linux-modules-nvidia|cuda-toolkit|cuda-keyring'
grep -RHnE 'developer.download.nvidia.com|download.docker.com|nvidia.github.io' \
  /etc/apt/sources.list /etc/apt/sources.list.d/ 2>/dev/null
```

记下已有源，后续只添加缺少的源。`lspci` 看不到显卡就先查硬件。已有驱动且 `nvidia-smi -L` 能列出全部卡时，先核对它是否支持目标 CUDA，符合要求就跳过驱动安装。遇到独立安装器（`.run`）留下的驱动，先确认原安装方式，不要混装。

### 1.1 在新机装显卡驱动

采用 Ubuntu 预编译内核模块时，按 [Ubuntu 驱动说明](https://ubuntu.com/server/docs/how-to/graphics/install-nvidia-drivers/)核对 `ubuntu-drivers devices` 推荐的分支。下面列出本机软件源中可选的包名。

```bash
uname -r
apt-cache pkgnames | grep -E '^(linux-modules-nvidia-|nvidia-driver-)' | sort -V
```

对照维护页选出匹配内核的模块包和同分支驱动包，逐项输入完整包名。若缺少候选版本，先查本机 Ubuntu 源的 `restricted` 组件和更新源。

```bash
read -rp '内核模块包全名（linux-modules-nvidia- 开头）：' module_pkg
read -rp '驱动包全名（nvidia-driver- 开头）：' driver_pkg
apt-cache policy "${module_pkg:?}" "${driver_pkg:?}"
sudo apt-get --simulate install "$module_pkg" "$driver_pkg"
```

两包都来自 Ubuntu，分支与硬件匹配且没有意外卸包时，在同一终端安装。

```bash
sudo apt-get install "${module_pkg:?}" "${driver_pkg:?}"
```

保留控制台，安装成功且确认新机可以重启后执行 `sudo reboot`。重新登录**新机**，检查每张卡的型号、UUID 和实际驱动版本。失败先查 `uname -r`、`modinfo nvidia` 及 `sudo journalctl -k -b | grep -i nvidia`，核对模块与内核版本、Secure Boot 签名。驱动通过后再往下走。

```bash
nvidia-smi -L
nvidia-smi --query-gpu=name,uuid,driver_version,memory.total --format=csv
```

### 1.2 在新机安装 CUDA 工具包

`nvidia-smi` 顶部显示驱动支持的 CUDA 版本。用 `nvcc` 核对系统工具包。按维护页输入目标版本，格式为「主版本.次版本」，例如 `13.5`，不带补丁号。下面各段在同一终端执行。

```bash
read -rp '目标 CUDA 版本（主版本.次版本）：' cuda_version
cuda_pkg="cuda-toolkit-${cuda_version/./-}"
cuda_dir="/usr/local/cuda-${cuda_version:?}"
printf '目标包：%s  安装目录：%s\n' "$cuda_pkg" "$cuda_dir"
test ! -x "$cuda_dir/bin/nvcc" || "$cuda_dir/bin/nvcc" --version
apt-cache policy "$cuda_pkg"
```

如果编译器已经是目标版本，直接做下方编译测试。已有可用源时跳过添加源。**只有本机为 Ubuntu amd64 且缺少 CUDA 源时**，按 [NVIDIA 安装指南](https://docs.nvidia.com/cuda/cuda-installation-guide-linux/)核对是否支持本机发行版。下方命令用 Ubuntu 版本号去掉小数点构造仓库地址。

```bash
. /etc/os-release
unset cuda_repo
if [[ "$ID" == ubuntu && "$(dpkg --print-architecture)" == amd64 ]]; then
  cuda_repo="https://developer.download.nvidia.com/compute/cuda/repos/ubuntu${VERSION_ID//./}/x86_64"
  printf '核对仓库：%s/\n' "$cuda_repo"
else
  echo '请按本机系统和架构另查安装方式，停止执行下面的添加源命令。'
fi
```

核对仓库确实提供下面的签名密钥包后再执行。若文件名或来源不符，先查该发行版的安装说明。

```bash
tmpdir=$(mktemp -d) &&
  curl -fSL "${cuda_repo:?}/cuda-keyring_1.1-1_all.deb" -o "$tmpdir/cuda-keyring.deb" &&
  sudo dpkg -i "$tmpdir/cuda-keyring.deb"
```

检查目标包和安装预演。

```bash
sudo apt-get update
apt-cache policy "${cuda_pkg:?}"
sudo apt-get --simulate install "$cuda_pkg"
```

检查可用磁盘和变动清单。若会替换已有驱动或删除其他组件，先查源优先级。确认无误后安装。

```bash
sudo apt-get install "${cuda_pkg:?}"
```

**编译测试**　用目标版本的编译器构建一个统计 GPU 数量的小程序。

```bash
"${cuda_dir:?}/bin/nvcc" --version
work=$(mktemp -d)
cat > "$work/check.cu" <<'CUDA'
#include <cuda_runtime.h>
#include <cstdio>
int main() {
    int count = 0;
    cudaError_t status = cudaGetDeviceCount(&count);
    std::printf("%s, GPUs=%d\n", cudaGetErrorString(status), count);
    return status != cudaSuccess || count == 0;
}
CUDA
"$cuda_dir/bin/nvcc" "$work/check.cu" -o "$work/check" && "$work/check"
```

`release` 后应显示目标版本。没有设备限制的新机控制台中，`GPUs=` 后的数字应与 `nvidia-smi -L` 列出的卡数一致。将工具包的实际路径记入维护页，作业需要直接调用 `nvcc` 时把该目录下的 `bin` 加入作业的 `PATH`。

<a id="slurm-packages"></a>

## 2. 安装 Slurm 执行端和 MUNGE

**控制节点**只查版本和服务账号。记下控制器的 Slurm 版本，以它的主、次版本确定新机的[版本分支](https://slurm.schedmd.com/upgrades.html)。同时记录已运行的计算节点版本，供核对。此次不升级控制器。

```bash
scontrol show config | grep SLURM_VERSION
sinfo -N -o "%N %v"
id slurm
```

**新机**先看 `getent passwd slurm` 和 `getent group slurm`。若都存在且编号与控制节点一致，跳过创建。如果两者均不存在，输入控制节点的 `id slurm` 输出中 uid 和 gid 的数字部分。

```bash
read -rp '控制节点的 slurm UID: ' slurm_uid
read -rp '控制节点的 slurm GID: ' slurm_gid
getent passwd "${slurm_uid:?}"
getent group "${slurm_gid:?}"
```

仅当两次查询均无记录时才创建。若名字或编号冲突，先核实已有账号的用途。

```bash
sudo groupadd --system --gid "$slurm_gid" slurm
sudo useradd --system --uid "$slurm_uid" --gid slurm --no-create-home \
  --home-dir /var/lib/slurm --shell /usr/sbin/nologin slurm
```

在**新机**核对账号并查看可安装的软件包。

```bash
id slurm
packages=(slurmd slurm-client slurm-wlm-basic-plugins munge)
sudo apt-get update
apt-cache policy "${packages[@]}"
sudo apt-get --simulate install "${packages[@]}"
```

核对三个 Slurm 包的候选版本来自同一构建，与控制器同分支。对照[目标服务器维护页](12-node-maintenance.md)和[Ubuntu 安全公告](https://ubuntu.com/security/notices)检查该发行版的安全更新。若候选包缺少必要修复或分支不符，先核实本机适用的软件源和更新权限，保留待登记状态。不要复制其他发行版的软件源或单独升级新机的 Slurm 分支。
{: .pg-warn }

确认预演未引入控制服务 `slurmctld`、记账服务 `slurmdbd` 或意外卸包后，在**新机同一终端**执行。`slurmd` 是计算节点执行作业的服务，`-C` 只探测硬件。先启用开机启动，等剧本下发配置再启动服务。

```bash
sudo apt-get install "${packages[@]}"
dpkg-query -W -f='${Package}=${Version}\n' "${packages[@]}"
sudo install -d -o slurm -g slurm -m 0755 /var/log/slurm
sudo install -d -o root -g root -m 0755 /var/lib/slurm/slurmd
sudo systemctl enable slurmd
slurmd -V
srun --version
munge --version
sudo slurmd -C
nvidia-smi -L
```

**第一趟到此结束。** 保存 Slurm 版本、`slurmd -C` 的完整输出和显卡清单，回到[记录硬件和 SSH 指纹](07-add-node-checklist.md#record-hardware)。完成登记、管理员 SSH 和内网解析后再继续。

<a id="after-access"></a>

### MUNGE 联调

**第二趟从这里开始。** 先完成[首次接入管理网络](07-add-node-checklist.md#first-access)。MUNGE 用共享密钥验证集群身份。下列命令都由 `administrator` 在**控制节点同一个终端**执行。SSH 只从控制节点发起，不给新机反向登录权限。

```bash
read -rp '新机已核实的短主机名：' node
read -rp '新机已核实的业务 IPv4 地址：' node_ip
resolved=$(getent ahostsv4 "$node" | awk '{print $1}' | sort -u)
printf '目标：%s  维护页地址：%s  实际解析：%s\n' "$node" "$node_ip" "$resolved"
```

只有目标名正确，且解析结果仅有维护页上已核实的业务地址，才检查远程身份和两端时钟。若结果为空、含多个地址或出现管理口地址，先排查内网解析。

```bash
ssh -o BatchMode=yes "administrator@$node" \
  'hostname -s; sudo -n id -u; getent ahostsv4 epic-cluster-controller-01; timedatectl show -p NTPSynchronized'
timedatectl show -p NTPSynchronized
```

依次确认新机短主机名与 `$node` 一致，免密提权返回 `0`，控制节点地址正确，两台机器的 `NTPSynchronized` 都为 `yes`。以下操作只用于首次加入本集群的新机，会替换安装时随机生成的本机密钥。不要把密钥打印到屏幕、放进仓库或经个人电脑中转。

```bash
sudo -v
size=$(sudo stat -c %s /etc/munge/munge.key)
if [[ -n "$node_ip" && "$resolved" == "$node_ip" && $size =~ ^[1-9][0-9]*$ ]]; then
  sudo -n cat /etc/munge/munge.key | ssh -T -o BatchMode=yes "administrator@$node" \
    "sudo -n bash -eu -c '
      umask 077
      tmp=\$(mktemp /etc/munge/.key.XXXXXXXX)
      trap \"rm -f -- \$tmp\" EXIT
      cat > \"\$tmp\"
      test \"\$(stat -c %s \"\$tmp\")\" = $size
      chown munge:munge \"\$tmp\"
      chmod 0400 \"\$tmp\"
      mv -f \"\$tmp\" /etc/munge/munge.key
      systemctl enable munge
      systemctl restart munge
      stat -c \"%U:%G %a %n\" /etc/munge/munge.key
    '"
fi
```

确认显示 `munge:munge 400 /etc/munge/munge.key`。下面分别让两台机器签发凭据，另一台解码。两次都要看到 `STATUS: Success`。失败先核对时间、密钥来源和 `sudo journalctl -u munge -b`。

```bash
munge -n | ssh -T "administrator@$node" unmunge
ssh -T "administrator@$node" munge -n | unmunge
```

以下回到**新机**，仅标注基准机的查询在已验收的计算节点执行。

## 3. Docker 软件源

在**新机**准备 Docker，供 GPU 监控使用。若已有可用的 Docker CE，直接检查服务。若已有 `docker.io`、`containerd` 或正在运行的容器，先按 [Docker 官方说明](https://docs.docker.com/engine/install/ubuntu/)核对冲突和迁移影响。以下添加软件源的步骤只在缺少该源时执行一次。

```bash
sudo install -d -m 0755 /etc/apt/keyrings
tmpdir=$(mktemp -d)
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o "$tmpdir/docker.asc"
gpg --show-keys --with-fingerprint "$tmpdir/docker.asc"
```

核对官方公钥指纹和本机代号后写入源。

```bash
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

用本机源提供的版本。每次预演都检查来源、版本和卸包列表，确认后再执行安装行。不要把普通用户加入 `docker` 组。

```bash
sudo apt-get update
docker_pkgs=(docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin)
apt-cache policy "${docker_pkgs[@]}"
sudo apt-get --simulate install "${docker_pkgs[@]}"
```

```bash
sudo apt-get install "${docker_pkgs[@]}"
sudo systemctl enable --now docker
sudo docker version
sudo docker ps
```

## 4. NVIDIA Container Toolkit

这一步让容器能看到宿主机 GPU。先查已有源，若已提供下方四个同版软件包，可跳过添加源。需要时按 [NVIDIA 官方说明](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html)下载公钥并核对指纹。

```bash
tmpdir=$(mktemp -d)
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey -o "$tmpdir/nvidia.asc"
gpg --show-keys --with-fingerprint "$tmpdir/nvidia.asc"
```

```bash
sudo install -d -m 0755 /etc/apt/keyrings
sudo install -m 0644 "$tmpdir/nvidia.asc" /etc/apt/keyrings/nvidia-container.asc
echo 'deb [signed-by=/etc/apt/keyrings/nvidia-container.asc] https://nvidia.github.io/libnvidia-container/stable/deb/$(ARCH) /' |
  sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list
sudo apt-get update
```

```bash
gpu_pkgs=(nvidia-container-toolkit nvidia-container-toolkit-base libnvidia-container-tools libnvidia-container1)
apt-cache policy "${gpu_pkgs[@]}"
sudo apt-get --simulate install "${gpu_pkgs[@]}"
```

确认四个包版本一致、没有运行中的容器，已有 `/etc/docker/daemon.json` 时先备份。配置后 Docker 应返回 `active`。

```bash
sudo apt-get install "${gpu_pkgs[@]}"
nvidia-ctk --version
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
sudo systemctl is-active docker
```

## 5. DCGM Exporter 镜像

DCGM Exporter 采集 GPU 指标。剧本只使用本地镜像，启动时不会自动下载。从[各节点维护状态](12-node-maintenance.md)选一台已验收的**基准机**，查看镜像摘要和采集程序版本。

```bash
sudo docker image inspect nvcr.io/nvidia/k8s/dcgm-exporter:latest |
  jq -r '.[0].RepoDigests[]'
/usr/local/bin/node_exporter --version
/opt/nvitop-exporter/bin/python -m pip show nvitop-exporter | grep '^Version:'
```

回到**新机**，输入 `nvcr.io/nvidia/k8s/dcgm-exporter@sha256:` 后的 64 位摘要。若基准机没有摘要，先从 [NVIDIA 镜像仓库](https://catalog.ngc.nvidia.com/orgs/nvidia/teams/k8s/containers/dcgm-exporter)核对兼容版本和摘要。以下用摘要下载，再加上剧本要求的本地标签。

```bash
read -rp 'DCGM 镜像摘要（不带 sha256:）: ' digest
image="nvcr.io/nvidia/k8s/dcgm-exporter@sha256:${digest:?}"
tag=nvcr.io/nvidia/k8s/dcgm-exporter:latest
sudo docker pull "$image" && sudo docker tag "$image" "$tag"
sudo docker run --rm --pull never --gpus all --entrypoint nvidia-smi "$tag" -L
nvidia-smi -L
```

容器与新机应列出相同的显卡和 UUID。常驻服务交给后面的监控剧本。

## 6. Exporter 文件和运行目录

在**新机**按[监控安装第 2 节](../other/bootstrap-monitoring.md#2-手工安装主机和控制端程序)执行定义 `install_epic_metrics_binary` 并安装 `node_exporter` 的那一段，输入基准版本和官方压缩包校验值。到 `install_epic_metrics_binary node_exporter` 为止，跳过控制节点的 Prometheus 安装。

然后为 [nvitop-exporter](https://pypi.org/project/nvitop-exporter/) 单独建 Python 环境。输入基准机核对过、兼容本机 Python 的版本。若出现依赖冲突，先核对支持的 Python 版本，避免复制旧机的虚拟环境。

```bash
sudo apt-get install python3-venv jq
read -rp 'nvitop-exporter 版本号: ' nvitop_version
sudo python3 -m venv /opt/nvitop-exporter
sudo /opt/nvitop-exporter/bin/python -m pip install "nvitop-exporter==${nvitop_version:?}"
sudo /opt/nvitop-exporter/bin/python -m pip check
/opt/nvitop-exporter/bin/nvitop-exporter --help
/usr/local/bin/node_exporter --version
sudo stat -c '%U:%G %a %n' /var/log/slurm /var/lib/slurm/slurmd
df -h /var/log/slurm /var/lib/slurm/slurmd
```

## 7. OOD Interactive Apps 运行时

Open OnDemand（OOD）门户在控制节点，网页应用实际由计算节点启动。先在**基准机**查询应用版本，记录 code-server 输出的第一列。

```bash
/opt/jupyterlab/bin/jupyter-lab --version
/opt/tensorboard/bin/tensorboard --version
/usr/local/bin/code-server --version
```

在**新机**使用本机发行版的 `ttyd` 和 NFS 客户端。确认模拟结果再安装。

```bash
sudo apt-get update
apt-cache policy ttyd
sudo apt-get --simulate install nfs-common openssl jq curl python3-venv ttyd
```

```bash
sudo apt-get install nfs-common openssl jq curl python3-venv ttyd
```

### 7.1 JupyterLab 和 TensorBoard

在新机上输入核实过的应用版本。首次建站没有基准机时，参考 [JupyterLab](https://pypi.org/project/jupyterlab/)、[TensorBoard](https://pypi.org/project/tensorboard/) 和 [code-server](https://github.com/coder/code-server/releases) 发布记录，选支持本机系统和 Python 的稳定版。

```bash
read -rp 'JupyterLab 版本号: ' JUPYTERLAB_VERSION
read -rp 'TensorBoard 版本号: ' TENSORBOARD_VERSION
sudo python3 -m venv /opt/jupyterlab
sudo /opt/jupyterlab/bin/python -m pip install "jupyterlab==${JUPYTERLAB_VERSION:?}"
sudo /opt/jupyterlab/bin/python -m pip check
sudo python3 -m venv /opt/tensorboard
sudo /opt/tensorboard/bin/python -m pip install "tensorboard==${TENSORBOARD_VERSION:?}"
sudo /opt/tensorboard/bin/python -m pip check
```

### 7.2 Code Server

沿用已验收的 standalone 安装方式。下载一份安装脚本，检查来源和内容，再对同一份脚本执行 dry run。

```bash
tmpdir="$(mktemp -d)"
read -rp 'code-server 版本号（不带 v）: ' CODE_SERVER_VERSION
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
ping -c 3 epic-cluster-controller-01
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

若有失败，按对应章节修复后复查。通过时，MUNGE 和 Docker 应已运行。把主机名、硬件、版本、镜像摘要和存储情况写入[这台服务器的维护页](12-node-maintenance.md)。复核管理方式对应的 GPU 访问策略，再回到[分阶段部署](07-add-node-checklist.md#4-分阶段部署)。
