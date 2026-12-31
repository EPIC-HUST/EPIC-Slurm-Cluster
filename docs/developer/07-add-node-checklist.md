---
layout: default
title: 新增计算节点
parent: 超级管理员
nav_order: 9
redirect_from:
  - /developer/08-compute-node-environment.html
---

<a id="新增节点-checklist"></a>

# 新增计算节点

适用于已有集群接入一台 Ubuntu amd64 GPU 服务器。从上到下操作，直到测试账号在新分区跑通作业。示例主机名 `epic-cluster-compute-example-01` 及同名分区都换成实际名称。

| 进度 | 在哪里操作 |
| --- | --- |
| [0 · 装机分卷和启用磁盘配额](#prepare-quota) | 新机控制台，已有系统也从这里检查 |
| [1 · 确认地址和主机名](#identify-node) | 路由器、新机 |
| [2 · 安装驱动、CUDA、Miniconda 和 Slurm，记录硬件](#prepare-node) | 新机，控制节点只查编号 |
| [3 · 登记节点、开通 SSH 和 MUNGE](#3-仓库声明) | 开发机、控制节点 |
| [4 · 安装容器、监控和网页应用](#runtime) | 新机，查询镜像时切到已有 GPU 节点 |
| [5 · 同步用户、初始化工作盘、部署集群服务](#deploy-node) | 控制节点、[新机工作盘](#init-workspace) |
| [6 · 开放分区、测试并交接](#accept-node) | 开发机、控制节点、网页门户 |

第 4 节可按进度继续：[Docker](#3-docker-软件源) · [DCGM 镜像](#gpu-metrics) · [监控采集](#metrics-tools) · [网页应用](#7-ood-interactive-apps-运行时)。

<a id="prepare-quota"></a>

## 0. 装机分卷和启用磁盘配额

**不用配额的节点**直接进入第 1 节，主机配置中省略 `disk_quotas`。

**新装系统**　若按 A100 和 3090 的策略分别限制主目录和工作区，安装 Ubuntu 时给 `/home`、`/workspace` 各分一个独立的 ext4 文件系统。两个逻辑卷可以在同一块盘上。只建两个目录无法分别限制同一用户的用量。

**安装完成或中途补配**　在新机检查。只管理一个卷时，只查对应的挂载点。

```bash
findmnt -T /home -o TARGET,SOURCE,FSTYPE,UUID,OPTIONS
findmnt -T /workspace -o TARGET,SOURCE,FSTYPE,UUID,OPTIONS
sudo apt update
sudo apt install quota e2fsprogs
sudo env LC_ALL=C quotaon -pu /home /workspace
```

| 看到的结果 | 下一步 |
| --- | --- |
| `TARGET` 是 `/` 或两个目录共用一个卷 | 先确认是否漏挂载。若确实共用，只能按实际挂载点设一份配额，或先规划数据迁移、分卷。 |
| 每个目标都显示 `user quota on … is on` | 跳过初始化，继续第 1 节。中途补配的机器直接回到配额预检。 |
| 挂载点正确，但显示 `is off` 或 `not found or has no quota enabled` | 按下面步骤检查并补齐 ext4 配额。`quotaon -p` 只查询状态，不能凭返回码判断。 |

### 为未启用配额的 ext4 卷补配

{% include deploy/ext4-quota.md %}

**回到新机正常系统**　再次执行 `sudo env LC_ALL=C quotaon -pu /home /workspace`，逐项确认 `is on`。如果已有用户配额 inode 但仍显示 `is off`，检查挂载选项后用 `sudo quotaon -vu /home` 启用该卷，工作区换成 `/workspace`，然后重新查询。仍未通过时先停止部署。

<a id="identify-node"></a>

## 1. 确认地址和主机名

**新机控制台**　业务网口使用 DHCP。运行 `ip -br link`，记下接入内网的网卡 MAC。

**路由器**　在 DHCP 分配列表中选中该 MAC，绑定未占用的固定地址。受控节点使用 `192.168.77.10–49`，自由节点使用 `192.168.77.100–199`。共享网口的 BMC 有单独的 MAC 和租约。

**新机控制台**　更新租约后确认业务 IP 和网关。默认网关应为 `192.168.77.251`。

```bash
ip -br -4 addr
ip -4 route show default
```

**新机 · administrator**

1. 设置主机名，格式为 `epic-cluster-compute-<型号>-<序号>`。

   ```bash
   sudo hostnamectl set-hostname epic-cluster-compute-example-01
   ```

2. 查看主机名，输出应与刚设置的名称一致。

   ```bash
   hostname -s
   ```

<a id="prepare-node"></a>
<a id="base-system"></a>

## 2. 安装基础环境，获取硬件参数

**新机 · administrator**　安装管理工具并启用 SSH 和时间同步。

{% include deploy/base.md %}

{% include deploy/gpu.md %}

{% include deploy/miniconda.md %}

<a id="slurm-packages"></a>

### 安装 Slurm 执行端和 MUNGE

**控制节点**　记下 `slurm` 的用户编号 UID 和组编号 GID。

```bash
id slurm
```

**新机**　使用相同的编号创建用户和组。将示例中的 `980` 换成 UID，`981` 换成 GID。

{% include deploy/slurm-account.md %}

{% include deploy/slurm-repo.md %}

**新机**　安装 Slurm 25.11 和 MUNGE。

{% include deploy/slurmd.md %}

<a id="record-hardware"></a>

### 记录新机的 CPU、内存和显卡数量

```bash
slurmd -C
nvidia-smi -L
```

记下第一条输出中的 CPU 拓扑和 `RealMemory`，再数第二条列出的物理显卡。第 3.3 节会用到这些值。

<a id="3-仓库声明"></a>

## 3. 登记新机，接通管理网络

**开发机 · Git Bash**　在仓库根目录执行，以下四个文件的路径都相对于 `ansible/`。

```bash
cd ansible
```

### 3.1 在主机清单里加两行

在 `inventory/hosts.yml` 的 `all → children` 下，把新机加入一个管理组和 `gpu_nodes`。受控节点用 `controlled_compute_nodes`，自由节点用 `free_compute_nodes`。以下示例为受控节点。

```yaml
    controlled_compute_nodes:
      hosts:
        epic-cluster-compute-example-01:
    gpu_nodes:
      hosts:
        epic-cluster-compute-example-01:
```

### 3.2 登记业务 IP

在 `inventory/group_vars/all/network.yml` 的 `cluster_network_hosts` 下追加新机。将示例地址 `192.168.77.49` 换成新机分配到的业务 IP。

```yaml
cluster_network_hosts:
  epic-cluster-compute-example-01: 192.168.77.49
```

<a id="node-hardware"></a>

### 3.3 填写硬件和调度参数

在 `inventory/host_vars/` 下为新机创建文件，例如 `epic-cluster-compute-example-01.yml`。

{% include deploy/resources.md %}

新机有独立可写的 `/workspace` 时，先确认挂载点为 `root:root 0755`，不要递归修改盘内权限。按 A100-01 和 3090-01 的配置，在同一文件中加入以下两行。没有工作盘时省略。工作盘目录和磁盘配额可分别启用。

```yaml
workspace_enabled: true
workspace_shared_cache_enabled: true
```

第二行允许本机所有启用账号共同读写 pip 和 Conda 缓存。需要隔离缓存时省略第二行，详见[工作盘目录与权限](workspace-proposal.md)。

按新机的策略修改计费权重和网页显示名。第 0 节启用了配额的节点，在同一文件中按实际挂载点追加策略。以下是 A100 和 3090 的配置，已有声明无需重复添加。

```yaml
disk_quotas:
  - filesystem: /home
    soft_gib: 20
    hard_gib: 30
    grace_period_seconds: 259200
  - filesystem: /workspace
    soft_gib: 512
    hard_gib: 0
    grace_period_seconds: 604800
```

每个用户的主目录软限额 20 GiB、硬限额 30 GiB、宽限期 3 天。工作区软限额 512 GiB、宽限期 7 天，`hard_gib: 0` 表示不设硬限额。Ansible 负责检查文件系统、设置限额和宽限期、部署 OOD 报告采集器。它不会改分区、改 `fstab` 或卸载磁盘。

分区默认在注册时开放（`UP`）。如果需要先关闭分区，等测试账号就绪后再开放，只在新机的文件末尾添加这一行。

```yaml
slurm_partition_state: INACTIVE
```

<a id="register-partition"></a>

### 3.4 登记同名分区并提交配置

在 `vars/slurm_partitions.yml` 的 `slurm_partitions` 列表末尾追加以下条目。自由节点将 `controlled` 换成 `free`。

```yaml
  - name: epic-cluster-compute-example-01
    host: epic-cluster-compute-example-01
    management_class: controlled
```

将四个文件提交到仓库，合入 `main`。

```bash
git add inventory/hosts.yml inventory/group_vars/all/network.yml \
  inventory/host_vars/epic-cluster-compute-example-01.yml vars/slurm_partitions.yml
git commit -m "Register epic-cluster-compute-example-01"
git push origin main
```

<a id="first-access"></a>

### 3.5 同步控制节点的仓库

**控制节点 · 仓库所有者**　更新到 `main`，核对最新提交。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
git pull --ff-only origin main
git log -1 --oneline
```

<a id="controller-shell"></a>

### 3.6 在控制节点发布主机名映射

**控制节点 · administrator**

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
sudo ansible-playbook playbooks/cluster_hosts.yml --limit controllers
```

汇总应显示 `failed=0`、`unreachable=0`。

<a id="verify-ssh"></a>

### 3.7 配置免密登录和免密 sudo

{% include deploy/admin-access.md %}

<a id="quota-preflight"></a>

**声明了配额的节点**　免密登录打通后，先在控制节点检查磁盘，再继续部署。

```bash
sudo ansible-playbook playbooks/disk_quotas.yml --limit epic-cluster-compute-example-01 --check --tags quota_preflight
```

确认每个目标都通过了用户配额检查，且 `changed=0`、`failed=0`。如果此前已完成第 5.3 节，只需接着执行第 5.4 节。

### 3.8 同步计算节点的主机名映射

**控制节点**　向已接入内网的计算节点同步地址表。

```bash
sudo ansible-playbook playbooks/cluster_hosts.yml --limit compute_nodes
```

汇总应显示 `failed=0`、`unreachable=0`。若已登记的内网节点临时离线，可将这里的 `compute_nodes` 换成 `'compute_nodes:!要跳过的主机名'`。

<a id="after-access"></a>

### 3.9 分发并验证 MUNGE 密钥

**控制节点 · administrator**　只向新机复制集群密钥并重启新机的 MUNGE。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
sudo ansible epic-cluster-compute-example-01 -m copy \
  -a 'src=/etc/munge/munge.key dest=/etc/munge/munge.key owner=munge group=munge mode=0400'
sudo ansible epic-cluster-compute-example-01 -m systemd -a 'name=munge enabled=true state=restarted'
```

{% include deploy/munge-test.md %}

<a id="runtime"></a>

## 4. 安装容器、监控和网页应用

{% include deploy/docker.md %}

<a id="gpu-metrics"></a>

### 查出已有节点的镜像和软件版本

**已有 GPU 节点（例如 4070-01）**　复制第一条命令输出的完整镜像地址，记下其余程序的版本号，后面用来替换各自的 `X.Y.Z`。新机还没有镜像，在新机查询会看到 `No such image`。

{% raw %}
```bash
sudo docker image inspect --format='{{index .RepoDigests 0}}' nvcr.io/nvidia/k8s/dcgm-exporter:latest
node_exporter --version
/opt/nvitop-exporter/bin/pip show nvitop-exporter
/opt/jupyterlab/bin/jupyter-lab --version
/opt/tensorboard/bin/tensorboard --version
/usr/local/bin/code-server --version
```
{% endraw %}

### 在新机下载并验证 DCGM Exporter 镜像

{% include deploy/dcgm.md %}

<a id="metrics-tools"></a>

### 安装 node_exporter

**新机**　接下来的安装都在新机执行。

{% include deploy/node-exporter.md %}

{% include deploy/nvitop.md %}

<a id="7-ood-interactive-apps-运行时"></a>

### 安装网页应用运行环境

{% include deploy/ood.md %}

<a id="ssh-gpu"></a>

### 仅受控节点限制 SSH 会话使用 GPU

自由节点直接进入第 5 节。

{% include deploy/gpu-login.md %}

<a id="4-分阶段部署"></a>
<a id="deploy-node"></a>

## 5. 分阶段部署

**控制节点 · administrator**　回到 Ansible 目录，依次运行本节剧本。每次汇总应显示 `failed=0`、`unreachable=0`。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
```

<a id="sync-users"></a>
<a id="sync-ssh"></a>
<a id="sync-associations"></a>

### 5.1 同步用户、SSH 公钥和分区授权

```bash
sudo ansible-playbook playbooks/users.yml --limit epic-cluster-compute-example-01
sudo ansible-playbook playbooks/ssh_access.yml --limit controllers,epic-cluster-compute-example-01
sudo ansible-playbook playbooks/slurm_associations.yml
```

<a id="init-workspace"></a>

### 验证新机的 `/workspace` 初始化

{% include deploy/workspace.md %}

<a id="register-slurm"></a>
<a id="check-registration"></a>

### 5.2 注册 Slurm 节点

**控制节点**　回到仓库的 `ansible/` 目录。所有节点都可连接时，运行下面一条命令。

```bash
sudo ansible-playbook playbooks/slurm.yml
```

如果暂时跳过 4070-02，改用下面这条。保留单引号和控制节点，不能只选新机。

```bash
sudo ansible-playbook playbooks/slurm.yml --limit 'all:!epic-cluster-compute-rtx4070-02'
```

两种方式都会在配置中保留全部节点和分区。Ansible 只向选中的主机分发文件，并在控制节点上验证本次选中的计算节点及其分区。排除只对这一次命令生效。

在控制节点查看新机和同名分区。两条命令都要换成实际主机名。

```bash
scontrol show node epic-cluster-compute-example-01
scontrol show partition epic-cluster-compute-example-01
```

`CPUTot`、`RealMemory`、`Gres` 应与新机配置一致，`SlurmdStartTime` 应有时间。分区只包含新机，默认显示 `State=UP`，手动关闭时显示 `State=INACTIVE`。

<a id="monitor-node"></a>
<a id="publish-ood"></a>

### 5.3 发布监控和网页应用

**控制节点**　所有节点都可连接时执行。

```bash
sudo ansible-playbook playbooks/monitoring.yml
sudo ansible-playbook playbooks/ood.yml
```

如果继续跳过 4070-02，改用以下命令。OOD 的 NFS 导出仍包含全部计算节点，控制节点必须能解析导出表里的主机名。若 4070-02 暂时无法解析，先恢复它的地址映射再发布 OOD。

```bash
sudo ansible-playbook playbooks/monitoring.yml --limit 'all:!epic-cluster-compute-rtx4070-02'
sudo ansible-playbook playbooks/ood.yml --limit 'all:!epic-cluster-compute-rtx4070-02'
```

在 Prometheus 的 **Targets** 页面确认新机的采集目标为 `UP`。被跳过的机器仍在监控列表里，离线时可能显示 `DOWN`。

<a id="node-quotas"></a>

### 5.4 设置磁盘配额

仅在新机声明了 `disk_quotas` 时执行。此时用户已同步，OOD 的报告目录也已挂载。

```bash
sudo ansible-playbook playbooks/disk_quotas.yml --limit epic-cluster-compute-example-01
```

**新机**　将 `alice` 换成一个已同步的普通集群用户。核对各卷的软硬限额，定时器应显示 `active`。

```bash
sudo quota -vs -u alice
systemctl is-active epic-disk-quota-collector.timer
```

若提示挂载点或用户配额未就绪，按[本页第 0 节](#prepare-quota)补配，再执行[只读预检](#quota-preflight)和本节。无需重新注册 Slurm。

<a id="accept-node"></a>

## 6. 开放分区并验收

<a id="test-access"></a>

### 6.1 给测试账号授权

**控制节点 · administrator**　将 `smoketest` 换成实际测试账号，添加新机作业权限。

```bash
sudo epic-user edit smoketest --access "epic-cluster-compute-example-01=slurm"
```

<a id="apply-test-access"></a>

```bash
sudo epic-user plan
sudo epic-user check
```

将示例版本号 `12` 换成 `plan` 输出的 `revision`。输出的关联记录应包含测试账号和新分区。

```bash
sudo epic-user apply --revision 12
sudo sacctmgr show association where Cluster=epic Partition=epic-cluster-compute-example-01 format=User,Account,Partition
```

<a id="open-partition"></a>

### 6.2 开放分区（仅限 INACTIVE）

分区已是 `UP` 时，直接进入第 6.3 节。

**开发机**　将新机的 `slurm_partition_state` 改为 `UP`，在仓库的 `ansible/` 目录提交并推送。

```bash
git add inventory/host_vars/epic-cluster-compute-example-01.yml
git commit -m "Open epic-cluster-compute-example-01 for testing"
git push origin main
```

**控制节点 · 仓库所有者**　拉取提交后重新发布 Slurm 配置。如果仍需跳过 4070-02，在下面的 `ansible-playbook` 命令末尾加上 `--limit 'all:!epic-cluster-compute-rtx4070-02'`。分区应显示 `State=UP`。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
git pull --ff-only origin main
sudo ansible-playbook playbooks/slurm.yml
scontrol show partition epic-cluster-compute-example-01
```

<a id="test-jobs"></a>

### 6.3 提交作业并启动网页应用

**控制节点 · 测试账号**　分别提交 CPU 和 GPU 作业。

```bash
srun -p epic-cluster-compute-example-01 --chdir=/tmp -t 00:05:00 hostname -s
srun -p epic-cluster-compute-example-01 --chdir=/tmp -t 00:05:00 --gres=gpu:1 nvidia-smi -L
```

第一条应输出新机名，第二条应列出分配的 GPU。

**网页门户 · 测试账号**　打开 **Interactive Apps → JupyterLab**，选择新分区并启动会话，在应用终端运行 `hostname -s`，确认输出为新机名后结束会话。

<a id="handover"></a>

### 6.4 撤销临时授权，分配正式权限

**控制节点 · administrator**　将 `smoketest` 换成第 6.1 节使用的测试账号。

```bash
sudo epic-user edit smoketest --access "epic-cluster-compute-example-01=none"
```

需要给正式用户开放作业权限时，将 `alice` 换成实际用户名，逐人执行。

```bash
sudo epic-user edit alice --access "epic-cluster-compute-example-01=slurm"
```

在控制节点一起发布本次权限变更。将 `13` 换成这次 `plan` 输出的 `revision`。

```bash
sudo epic-user plan
sudo epic-user check
sudo epic-user apply --revision 13
sudo epic-user show smoketest
```

确认测试账号已撤销新分区权限，正式用户可以在门户中选择该分区。
