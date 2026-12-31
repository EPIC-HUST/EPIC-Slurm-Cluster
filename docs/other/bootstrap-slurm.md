---
layout: default
title: Slurm 与记账服务
parent: 部署指南
grand_parent: 超级管理员
nav_order: 3
---

# Slurm 与记账服务

沿用[上一章](bootstrap-ansible.md#first)定义的 `epic_playbook` 和 `epic_first`。首次部署时保持所有分区关闭。

## 1. 安装同一版本的 Slurm

每台新机用同一组 UID、GID 创建 `slurm` 服务账号。

```bash
read -rp 'Slurm UID: ' slurm_uid
read -rp 'Slurm GID: ' slurm_gid
sudo groupadd --system --gid "$slurm_gid" slurm
sudo useradd --system --uid "$slurm_uid" --gid slurm --no-create-home \
  --home-dir /var/lib/slurm --shell /usr/sbin/nologin slurm
```

<a id="slurm-repo"></a>

在 Ubuntu 24.04 上添加集群使用的 Slurm 25.11 软件源。

```bash
sudo apt-get update
sudo apt-get install software-properties-common
sudo add-apt-repository ppa:ubuntu-hpc/slurm-wlm-25.11
```

在各机的 Bash 中按角色选一行定义包列表。控制节点同时运行 MariaDB 和 SlurmDBD。

```bash
# 仅控制节点
packages=(munge slurm-client slurm-wlm-basic-plugins slurmctld slurmdbd slurm-wlm-mysql-plugin mariadb-server mariadb-client)
```

```bash
# 仅计算节点
packages=(munge slurm-client slurm-wlm-basic-plugins slurmd)
```

在各自的终端安装并创建目录。Slurm 软件包应同属 25.11 分支。

```bash
sudo apt-get update
sudo apt-get install "${packages[@]}"
dpkg-query -W -f='${Package}=${Version}\n' "${packages[@]}"
sudo install -d -o root -g root -m 0755 /etc/slurm
sudo install -d -o slurm -g slurm -m 0755 /var/log/slurm
```

控制节点创建状态目录。

```bash
sudo install -d -o slurm -g slurm -m 0700 /var/lib/slurm/slurmctld
```

计算节点创建工作目录。按 `slurmd -C` 和 `nvidia-smi -L` 输出填写[主机资源](../developer/07-add-node-checklist.md#node-hardware)。

```bash
sudo install -d -o root -g root -m 0755 /var/lib/slurm/slurmd
slurmd -C
nvidia-smi -L
```

## 2. 分发并验证 MUNGE 密钥

在控制节点的 `ansible/` 目录分发安装包生成的密钥，并启动各机的 MUNGE。

```bash
epic_slurm_hosts() {
  sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible "$@"
}
sudo chown munge:munge /etc/munge/munge.key
sudo chmod 0400 /etc/munge/munge.key
epic_slurm_hosts compute_nodes -m ansible.builtin.copy \
  -a 'src=/etc/munge/munge.key dest=/etc/munge/munge.key owner=munge group=munge mode=0400'
epic_slurm_hosts all -m ansible.builtin.systemd_service \
  -a 'name=munge enabled=true state=restarted'
```

依次将 `node` 换成各计算节点。两次解码都应显示 `STATUS: Success`。

```bash
node=epic-cluster-compute-rtx4070-01
munge -n | sudo ssh -i /home/administrator/.ssh/id_ed25519 "administrator@$node" unmunge
sudo ssh -i /home/administrator/.ssh/id_ed25519 "administrator@$node" munge -n | unmunge
```

## 3. 写入关闭所有分区的初始配置

在控制节点生成并分发配置。集群名应为 `epic`，分区状态应为 `INACTIVE`。

```bash
for file in slurm.conf cgroup.conf gres.conf
do
  epic_slurm_hosts all -e slurm_partition_state=INACTIVE \
    -m ansible.builtin.template \
    -a "src=$PWD/roles/slurm/templates/$file.j2 dest=/etc/slurm/$file owner=root group=root mode=0644" || break
done
grep -E '^(ClusterName|SlurmctldHost|AccountingStorage|PartitionName|    State=)' /etc/slurm/slurm.conf
```

## 4. 初始化 MariaDB 和 SlurmDBD

在控制节点以单步模式首次部署。前面的任务输入 `y`，最后一项 `Confirm that the existing Slurm controller still answers` 输入 `n`。控制器将在下一节启动。

```bash
sudo systemctl enable --now mariadb
epic_playbook playbooks/slurmdbd.yml --ask-vault-pass --step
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
epic_slurm_hosts compute_nodes -m ansible.builtin.systemd_service \
  -a 'name=slurmd enabled=true state=started'
epic_playbook playbooks/slurm.yml -e slurm_partition_state=INACTIVE
sinfo -N -l
```

三台节点应注册成功，所有分区仍为 `INACTIVE`。

## 6. 同步首批 Account 和分区授权

在控制节点同步记账账户、服务等级和分区授权。

```bash
epic_first playbooks/slurm_associations.yml
sudo sacctmgr -P show assoc WOPLimits Cluster=epic \
  format=Account,User,Partition,Fairshare,GrpTRES,QOS,DefaultQOS
```

关联表应列出首批用户和对应分区。继续[部署门户](bootstrap-ood.md)。
