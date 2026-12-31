---
layout: default
title: 新增计算节点
parent: 超级管理员
nav_order: 9
---

<a id="新增节点-checklist"></a>

# 新增计算节点

在已分配[业务 IP](11-network-address-plan.md#地址分配)的 Ubuntu 新机上安装软件，在开发机登记配置，在控制节点用 Ansible 部署。下文以 `epic-cluster-compute-example-01` 为例，执行时换成实际主机名。分区名与主机名相同。

<a id="identify-node"></a>

## 1. 设置主机名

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

## 2. 安装基础环境，获取硬件参数

**新机 · administrator**　完成[计算节点环境安装第 1、2 节](08-compute-node-environment.md#base-system)，安装基础软件、显卡驱动、CUDA 和 Slurm 执行端。

<a id="record-hardware"></a>

```bash
slurmd -C
nvidia-smi -L
```

用第一条输出填写 [CPU 和内存参数](#node-hardware)，用第二条输出确定物理显卡数量。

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

新建 `inventory/host_vars/<主机名>.yml`。以这组 `slurmd -C` 输出为例。

```text
CPUs=32 Boards=1 SocketsPerBoard=1 CoresPerSocket=16 ThreadsPerCore=2 RealMemory=128000
```

前五项按输出填写。`slurm_real_memory` 填实际内存减去系统预留量，示例中为 `128000 − 2000 = 126000` MB。示例有一张显卡，拆成两份共享额度（shard），每份按半张卡计费。

```yaml
slurm_cpus: 32
slurm_boards: 1
slurm_sockets_per_board: 1
slurm_cores_per_socket: 16
slurm_threads_per_core: 2
slurm_real_memory: 126000
slurm_gpu_count: 1
slurm_gpu_shards_per_gpu: 2
slurm_select_type_parameters: CR_Core
slurm_oversubscribe: "NO"
slurm_tres_billing_weights: "CPU=0.1,GRES/gpu=1,GRES/shard=0.5"
ood_display_name: "Example GPU × 1 — Node 01 — Controlled"
slurm_partition_state: INACTIVE
```

按新机的策略填写计费权重和网页显示名。新分区设为 `INACTIVE`，测试时再开放。需要磁盘配额时在此文件添加 `disk_quotas`。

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
git commit -m "Register epic-cluster-compute-example-01 with an inactive Slurm partition"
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

**控制节点**　首次登录新机。

```bash
sudo ssh administrator@epic-cluster-compute-example-01
```

首次连接时确认主机指纹，输入 `yes`，再输入新机的 `administrator` 密码。登录后执行 `exit` 返回控制节点。

**控制节点**　配置免密登录和免密 `sudo`。

```bash
sudo ansible-playbook playbooks/bootstrap.yml --limit epic-cluster-compute-example-01 -kK
```

`SSH password` 输入新机的 `administrator` 密码。`BECOME password` 输入新机的 `sudo` 密码，两者相同就直接回车。

最后一项显示 `ok` 即配置成功。

### 3.8 同步计算节点的主机名映射

**控制节点**

```bash
sudo ansible-playbook playbooks/cluster_hosts.yml --limit compute_nodes
```

汇总应显示 `failed=0`、`unreachable=0`。

<a id="runtime"></a>

### 3.9 安装运行环境

从 [MUNGE 联调](08-compute-node-environment.md#after-access)继续，完成集群认证、容器、监控采集程序和网页应用的安装。

**受控计算节点**　[限制 SSH 会话使用 GPU](../other/bootstrap-acceptance.md#ssh-gpu)。自由节点跳过此项。

## 4. 分阶段部署

**控制节点 · administrator**　在[部署目录](#controller-shell)依次运行以下剧本。汇总应显示 `failed=0`、`unreachable=0`。

<a id="sync-users"></a>
<a id="sync-ssh"></a>
<a id="sync-associations"></a>

### 4.1 同步用户、SSH 公钥和分区授权

```bash
sudo ansible-playbook playbooks/users.yml --limit epic-cluster-compute-example-01
sudo ansible-playbook playbooks/ssh_access.yml --limit controllers,epic-cluster-compute-example-01
sudo ansible-playbook playbooks/slurm_associations.yml
```

<a id="register-slurm"></a>
<a id="check-registration"></a>

### 4.2 注册 Slurm 节点

**控制节点**　发布配置并查看节点和分区状态。

```bash
sudo ansible-playbook playbooks/slurm.yml
scontrol show node epic-cluster-compute-example-01
scontrol show partition epic-cluster-compute-example-01
```

`CPUTot`、`RealMemory`、`Gres` 应与[新机配置](#node-hardware)一致。同名分区只包含新机，状态为 `INACTIVE`。

<a id="monitor-node"></a>
<a id="publish-ood"></a>

### 4.3 发布监控和网页应用

```bash
sudo ansible-playbook playbooks/monitoring.yml
sudo ansible-playbook playbooks/ood.yml
```

在 Prometheus 的 **Targets** 页面确认新机的采集目标为 `UP`。网页应用在[第 5 节](#test-jobs)启动验证。

<a id="node-quotas"></a>

### 4.4 设置磁盘配额

仅在新机声明了 `disk_quotas` 时执行。

```bash
sudo ansible-playbook playbooks/disk_quotas.yml --limit epic-cluster-compute-example-01
```

## 5. 开放分区并验收

<a id="test-access"></a>

### 5.1 给测试账号授权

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

### 5.2 开放分区

**开发机**　将[新机配置](#node-hardware)中的 `slurm_partition_state` 改为 `UP`，提交到 `main`。

**控制节点**　[同步仓库](#first-access)后重新发布 Slurm 配置。分区应显示 `State=UP`。

```bash
sudo ansible-playbook playbooks/slurm.yml
scontrol show partition epic-cluster-compute-example-01
```

<a id="test-jobs"></a>

### 5.3 提交作业并启动网页应用

**控制节点 · 测试账号**　分别提交 CPU 和 GPU 作业。

```bash
srun -p epic-cluster-compute-example-01 --chdir=/tmp -t 00:05:00 hostname -s
srun -p epic-cluster-compute-example-01 --chdir=/tmp -t 00:05:00 --gres=gpu:1 nvidia-smi -L
```

第一条应输出新机名，第二条应列出分配的 GPU。

**网页门户 · 测试账号**　选择新分区[启动 JupyterLab](../user/01-quick-start.md#jupyterlab)，在应用终端运行 `hostname -s`，确认输出为新机名后结束会话。

<a id="handover"></a>

## 6. 撤销临时授权，分配正式权限

**控制节点 · administrator**　将 `smoketest` 换成第 5.1 节使用的测试账号。

```bash
sudo epic-user edit smoketest --access "epic-cluster-compute-example-01=none"
```

按[检查和部署](../admin/commands.md#检查和部署)发布修改。执行 `sudo epic-user show smoketest`，确认新机权限已撤销。然后按[用户管理](../admin/index.md#修改权限)分配正式权限。
