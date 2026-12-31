---
layout: default
title: Slurm 与记账服务
parent: 部署指南
grand_parent: 超级管理员
nav_order: 3
---

# Slurm 与记账服务

首次部署时保持所有分区关闭。

<a id="1-安装同一版本的-slurm"></a>

## 1. 安装 Slurm 25.11

**所有节点**　给 `slurm` 用户和组分配全站统一的编号。示例使用 UID `980` 和 GID `981`，请换成本站可用的编号。

```bash
sudo groupadd --system --gid 981 slurm
sudo useradd --system --uid 980 --gid slurm --home-dir /var/lib/slurm --shell /usr/sbin/nologin slurm
id slurm
```

<a id="slurm-repo"></a>

**Ubuntu 24.04**　添加 Ubuntu HPC 的 Slurm 25.11 软件源。Ubuntu 26.04 直接使用系统软件源，跳过这一步。

```bash
sudo apt update
sudo apt install software-properties-common
sudo add-apt-repository ppa:ubuntu-hpc/slurm-wlm-25.11
```

**控制节点**　安装调度、记账和数据库服务。

```bash
sudo apt update
sudo apt install munge slurm-client slurm-wlm-basic-plugins slurmctld
sudo apt install slurmdbd slurm-wlm-mysql-plugin mariadb-server mariadb-client
sudo install -d /etc/slurm
sudo install -d -o slurm -g slurm /var/log/slurm
sudo install -d -o slurm -g slurm -m 0700 /var/lib/slurm/slurmctld
slurmctld -V
slurmdbd -V
```

**计算节点**　安装 Slurm 执行端。

```bash
sudo apt update
sudo apt install munge slurm-client slurm-wlm-basic-plugins slurmd
sudo install -d /etc/slurm /var/lib/slurm/slurmd
sudo install -d -o slurm -g slurm /var/log/slurm
slurmd -V
```

三项版本都应为 `25.11.x`，补丁版本可以不同。

在每台计算节点上获取硬件参数，按输出填写[主机资源](../developer/07-add-node-checklist.md#node-hardware)。

```bash
slurmd -C
nvidia-smi -L
```

## 2. 分发并验证 MUNGE 密钥

在控制节点的 `ansible/` 目录分发安装包生成的密钥，并启动各机的 MUNGE。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
sudo chown munge:munge /etc/munge/munge.key
sudo chmod 0400 /etc/munge/munge.key
sudo ansible compute_nodes -m copy \
  -a 'src=/etc/munge/munge.key dest=/etc/munge/munge.key owner=munge group=munge mode=0400'
sudo ansible all -m systemd \
  -a 'name=munge enabled=true state=restarted'
```

以控制节点的 `administrator` 身份逐台验证。将示例主机名换成实际节点名，两条命令都应显示 `STATUS: Success`。

```bash
munge -n | ssh administrator@epic-cluster-compute-rtx4070-01 unmunge
ssh administrator@epic-cluster-compute-rtx4070-01 munge -n | unmunge
```

## 3. 写入关闭所有分区的初始配置

**控制节点**　依次发布分区、资源限制和 GPU 配置。

```bash
sudo ansible all -m template \
  -a 'src=roles/slurm/templates/slurm.conf.j2 dest=/etc/slurm/slurm.conf mode=0644' -e slurm_partition_state=INACTIVE
sudo ansible all -m template \
  -a 'src=roles/slurm/templates/cgroup.conf.j2 dest=/etc/slurm/cgroup.conf mode=0644'
sudo ansible all -m template \
  -a 'src=roles/slurm/templates/gres.conf.j2 dest=/etc/slurm/gres.conf mode=0644'
grep -E 'PartitionName=|State=INACTIVE' /etc/slurm/slurm.conf
```

每个分区都应显示 `State=INACTIVE`。

## 4. 初始化 MariaDB 和 SlurmDBD

在控制节点以单步模式首次部署。前面的任务输入 `y`，最后一项 `Confirm that the existing Slurm controller still answers` 输入 `n`。控制器将在下一节启动。

```bash
sudo systemctl enable --now mariadb
sudo ansible-playbook playbooks/slurmdbd.yml --ask-vault-pass --step
sudo sacctmgr ping
```

记账服务应返回 `UP`。

## 5. 登记集群并启动控制器

登记集群，按提示确认。查询结果应包含 `epic`。

```bash
sudo sacctmgr add cluster epic
sudo sacctmgr show cluster Name=epic format=Cluster
```

启动控制器，`scontrol ping` 应返回 `UP`。

```bash
sudo systemctl enable --now slurmctld
scontrol ping
```

启动计算节点的 `slurmd` 并发布调度配置。

```bash
sudo ansible compute_nodes -m systemd \
  -a 'name=slurmd enabled=true state=started'
sudo ansible-playbook playbooks/slurm.yml -e slurm_partition_state=INACTIVE
sinfo -N -l
```

三台节点应注册成功，所有分区仍为 `INACTIVE`。

## 6. 同步首批 Account 和分区授权

在控制节点同步记账账户、服务等级和分区授权。

```bash
sudo ansible-playbook playbooks/slurm_associations.yml -e @/root/epic-first/first.yml
sudo sacctmgr show assoc Cluster=epic format=Account,User,Partition
```

关联表应列出首批用户和对应分区。继续[部署门户](bootstrap-ood.md)。
