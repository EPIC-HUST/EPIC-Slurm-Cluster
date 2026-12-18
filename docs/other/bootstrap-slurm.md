---
layout: default
title: Slurm 与记账服务
parent: 部署指南
grand_parent: 附录
nav_order: 3
---

# Slurm 与记账服务

这一章在新集群上启动调度和记账服务，登记 `epic`，并核对首批用户能使用哪些分区。完成后，所有计算节点应已注册，所有分区仍保持 `INACTIVE`。等门户、配额、用户部署基线和管理员权限验收后，再开放作业提交。

先完成[上一章](bootstrap-ansible.md)的身份和 SSH 部署，准备好 Vault。以下 Ansible 命令都在控制节点的 `/srv/epic/repos/EPIC-Slurm-Cluster/ansible` 目录中运行，沿用上一章的 Bash 函数。新站点还没有 `applied.yml`，读取用户的剧本用 `epic_first` 传入已审核的 `/root/epic-first/first.yml`。其余剧本用 `epic_playbook`。

**首次部署不要直接执行 `site.yml`。** `slurmdbd.yml` 最后会检查控制器，`slurm_associations.yml` 即使在检查模式下也要查询已登记的集群和实时队列。到 `slurm.yml` 时才会写入客户端配置、补登记集群并请求控制器重载。下面根据现有任务拆开首次启动步骤，尚未在空机上完整演练。全过程只允许维护人员接入，保留 `AccountingStorageEnforce=limits,qos`。已有集群请按[变更流程](01-lab-deployment.md)操作。
{: .pg-warn }

## 1. 安装同一版本的 Slurm

在每台主机检查短主机名、时钟同步和名称解析。主机名须与 `inventory/hosts.yml` 一致，主机之间应能用这些名称互访。计算节点应能用 `nvidia-smi -L` 列出全部 GPU。按 [Slurm 安装要求](https://slurm.schedmd.com/quickstart_admin.html)统一用户与组的数字身份，特别检查 `slurm` 服务账号。各机独立自动分配的系统 UID 可能不同。

```bash
hostname -s
timedatectl show -p NTPSynchronized
getent hosts epic-cluster-controller-01
getent passwd slurm
getent group slurm
```

若所有新机都没有 `slurm` 用户和组，先选定全站预留、各机均空闲的系统 UID 和 GID。在每台主机输入相同的值，确认两次数字查询均无记录后，再执行创建命令。已有同名账号时先核对用途、UID 和 GID，遇到冲突暂停处理。

```bash
read -rp 'Slurm UID: ' slurm_uid
read -rp 'Slurm GID: ' slurm_gid
getent passwd "$slurm_uid"
getent group "$slurm_gid"
```

```bash
sudo groupadd --system --gid "$slurm_gid" slurm
sudo useradd --system --uid "$slurm_uid" --gid slurm --no-create-home \
  --home-dir /var/lib/slurm --shell /usr/sbin/nologin slurm
```

仓库按 Ubuntu 24.04 amd64 和 Slurm 25.11 系列配置。[Noble 默认源](https://packages.ubuntu.com/source/noble/slurm-wlm)提供的 23.11 缺少模板需要的功能。先检查站点软件源。若尚未配置 25.11 源，且已批准使用[计算节点安装记录](../developer/08-compute-node-environment.md)中的 Ubuntu HPC PPA，在各机添加一次。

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

```bash
sudo apt-get update
apt-cache policy "${packages[@]}"
sudo apt-get --simulate install "${packages[@]}"
```

对照全部主机的候选版本和模拟结果。Slurm 守护进程、客户端和插件要来自同一构建，不能意外删除组件、替换驱动或内核。确认后在同一终端安装并记下实际版本。

```bash
sudo apt-get install "${packages[@]}"
dpkg-query -W -f='${Package}=${Version}\n' "${packages[@]}"
id slurm
sudo install -d -o root -g root -m 0755 /etc/slurm
sudo install -d -o slurm -g slurm -m 0755 /var/log/slurm
```

在**控制节点**检查版本并准备本地持久状态目录。此时 `slurmctld`、`slurmdbd` 应尚未运行。若发现已有配置、状态或非空记账库，先确认是否需要恢复已有站点。

```bash
slurmctld -V
slurmdbd -V
systemctl is-active slurmctld slurmdbd
sudo install -d -o slurm -g slurm -m 0700 /var/lib/slurm/slurmctld
```

在**每台计算节点**准备本地工作目录。对照 `inventory/host_vars/<主机名>.yml` 核实 CPU 拓扑、每卡份数和 GPU 数量。`slurm_real_memory` 应在实测内存中留出系统余量。暂不启动 `slurmd`。

```bash
slurmd -V
slurmd -C
nvidia-smi -L
sudo install -d -o root -g root -m 0755 /var/lib/slurm/slurmd
```

## 2. 分发并验证 MUNGE 密钥

以下操作从控制节点执行。先确认 `compute_nodes` 只包含本次新建的可信主机，SSH 主机密钥已核实。分发会替换各新机软件包自动生成的独立密钥。

```bash
epic_slurm_hosts() {
  sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible "$@"
}
epic_slurm_hosts compute_nodes --list-hosts
sudo stat -c '%U:%G %a %s %n' /etc/munge/munge.key
```

保留控制节点安装包生成的非空密钥。仅当新站点控制节点从未生成过密钥且文件不存在时，按 [MUNGE 安装说明](https://github.com/dun/munge/wiki/Installation-Guide#creating-a-key)执行一次 `sudo -u munge /usr/sbin/mungekey`。若原文件为空或来源不明，先核实。不要在每台机器上分别生成集群密钥。

```bash
sudo chown munge:munge /etc/munge/munge.key
sudo chmod 0400 /etc/munge/munge.key
sudo test -s /etc/munge/munge.key
```

上一步成功后，通过 Ansible 的 SSH 连接从控制节点复制，保留站点权限 `munge:munge 0400`。不要启用差异输出或把密钥放进部署仓库。

```bash
epic_slurm_hosts compute_nodes -m ansible.builtin.copy \
  -a 'src=/etc/munge/munge.key dest=/etc/munge/munge.key owner=munge group=munge mode=0400'
epic_slurm_hosts all -m ansible.builtin.systemd_service \
  -a 'name=munge enabled=true state=restarted'
munge -n | unmunge
```

对每个计算节点各做一次双向解码。将示例主机名换成实际名称。两次都要显示 `STATUS: Success`。若本机通过而跨机失败，先核对时间同步和两端服务是否已重新加载同一把密钥。

```bash
node=epic-cluster-compute-rtx4070-01
munge -n | sudo ssh -i /home/administrator/.ssh/id_ed25519 "administrator@$node" unmunge
sudo ssh -i /home/administrator/.ssh/id_ed25519 "administrator@$node" munge -n | unmunge
```

## 3. 写入关闭所有分区的初始配置

`sacctmgr` 要从 `slurm.conf` 读取记账主机。首次启动前直接渲染仓库里的三份模板，暂不触发 `scontrol reconfigure`。命令行变量将所有主机分区设为 [`INACTIVE`](https://slurm.schedmd.com/slurm.conf.html)，既不接受提交，也不启动排队作业。

```bash
for file in slurm.conf cgroup.conf gres.conf
do
  epic_slurm_hosts all -e slurm_partition_state=INACTIVE \
    -m ansible.builtin.template \
    -a "src=$PWD/roles/slurm/templates/$file.j2 dest=/etc/slurm/$file owner=root group=root mode=0644" || break
done
```

三次渲染必须在所有目标上成功。若循环中断，先处理失败的主机并重新渲染，再检查配置。

```bash
epic_slurm_hosts all -m ansible.builtin.command -a 'sha256sum /etc/slurm/slurm.conf'
grep -E '^(ClusterName|SlurmctldHost|AccountingStorage|PartitionName|    State=)' /etc/slurm/slurm.conf
epic_slurm_hosts compute_nodes -m ansible.builtin.command -a '/usr/sbin/slurmd -G'
```

所有主机的主配置校验和应一致。集群名为 `epic`，记账服务指向控制节点，强制策略为 `limits,qos`。节点定义的 `State=UNKNOWN` 是初始值，每条 **PartitionName** 定义末尾必须为 `State=INACTIVE`。逐机检查 GPU 设备及 shard 总数，发现遗漏或冲突先修正硬件声明并重新渲染。

## 4. 初始化 MariaDB 和 SlurmDBD

控制节点的 `vars/secrets.yml` 应已用 Vault 加密，内含 64 位小写十六进制的 `slurmdbd_storage_password`。确认 `inventory/group_vars/all/slurm_accounting.yml` 中默认 4 GiB 缓冲池适合本机。先检查 MariaDB 本地 root 套接字登录和数据库状态。

```bash
sudo systemctl enable --now mariadb
sudo mariadb --protocol=socket --user=root -e 'SHOW DATABASES'
epic_playbook playbooks/slurmdbd.yml --ask-vault-pass --syntax-check
epic_playbook playbooks/slurmdbd.yml --ask-vault-pass --check
```

检查模式不会建库。正式执行时，剧本配置 MariaDB 本机监听，创建 `slurm_acct_db`，授权本机数据库用户 `slurm`，写入受保护的 `slurmdbd.conf` 并启动 SlurmDBD。SlurmDBD 自行建表。

```bash
epic_playbook playbooks/slurmdbd.yml --ask-vault-pass --step
```

首次使用 [Ansible 单步模式](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_startnstep.html)。逐项核对后输入 `y`，包括服务重启、端口和表检查。**仅在最后一项 `Confirm that the existing Slurm controller still answers` 输入 `n`**，下一节启动控制器后再完整执行。不要输入 `c`。若前面的任务失败，停止并[检查数据库和认证](../troubleshooting/09-slurmdbd.md)。

```bash
systemctl is-active mariadb slurmdbd
sudo ss -lntp | grep -E ':(3306|6819)\b'
sudo stat -c '%U:%G %a %n' /etc/slurm/slurmdbd.conf
sudo mariadb --protocol=socket --user=root -e 'SHOW TABLES FROM slurm_acct_db'
sudo sacctmgr ping
sudo sacctmgr list cluster format=Cluster
```

两个服务都应在运行，MariaDB 仅监听 `127.0.0.1:3306`，SlurmDBD 监听 `6819`。配置文件应为 `slurm:slurm 600`，库中已有表，`sacctmgr ping` 应返回 `is UP`。

## 5. 登记集群并启动控制器

按 [Slurm 记账服务的初始化顺序](https://slurm.schedmd.com/accounting.html)，首次启动控制器时 SlurmDBD 必须可用。若上一步集群列表为空，执行以下登记命令，核对集群名后确认。若已登记 `epic`，跳过此命令。发现其他集群记录时先核实数据库归属。

```bash
sudo sacctmgr add cluster epic
```

回读集群记录。

```bash
sudo sacctmgr show cluster Name=epic format=Cluster
```

确认查询结果包含 `epic` 后再启动控制器。

```bash
sudo systemctl enable --now slurmctld
scontrol ping
scontrol -o show partition
scontrol show config | grep -E 'ClusterName|AccountingStorage(Type|Host|Enforce|TRES)'
sudo sacctmgr show tres format=Type,Name,ID
squeue
```

控制器应回答 `is UP`，所有分区仍为 `INACTIVE`，强制项包含 `limits` 和 `qos`，队列可查且为空。控制器启动时会登记 `AccountingStorageTRES` 声明的资源。核对 `gres/gpu` 和 `gres/shard` 两项，缺失时先按 [Unknown TRES](../troubleshooting/10-unknown-tres.md) 排查，再创建涉及 GPU 限额的 Account。

现在补做完整的记账服务检查。

```bash
epic_playbook playbooks/slurmdbd.yml --ask-vault-pass
```

确认这次控制器检查通过后，启动计算端，核验节点注册和每台机器的同名分区。

```bash
epic_slurm_hosts compute_nodes -m ansible.builtin.systemd_service \
  -a 'name=slurmd enabled=true state=started'
epic_playbook playbooks/slurm.yml -e slurm_partition_state=INACTIVE
scontrol -o show node
sinfo -N -l
sinfo -R
```

每台节点应有版本和启动时间，GPU 和 shard 数量与声明一致。若出现 `INVAL`、`DRAIN` 或未注册，比较该机的 `slurmd -C`、`sudo slurmd -G` 与 `sudo journalctl -u slurmd -b`，查明原因再继续。首次为所有主机预写过配置，重复执行剧本时文件可能没有变化，必须显式启动服务。

## 6. 同步首批 Account 和分区授权

先核对 `vars/slurm_accounts.yml` 中的组织账户、`vars/slurm_partitions.yml` 中的分区和主机对应关系，以及 `vars/slurm_qos.yml` 中的 `project_qos_users`。这份名单只能包含首批清单里的用户。每人必须有已声明的 `slurm_account`。只有对应主机的 `access` 包含 `slurm`，且用户处于启用状态，才应出现该分区授权。单独的 SSH 权限不授予作业提交权。

```bash
epic_first playbooks/slurm_associations.yml --check
```

按人逐项核对 `authorization_matrix`、默认账户、QoS 和拟增删的关联。新库不应出现意外删除。默认 QoS 为 `normal`，只有指定用户可额外选择 `project`。确认后执行并读取数据库。

```bash
epic_first playbooks/slurm_associations.yml
sudo sacctmgr -P show account format=Account,Description,Organization
sudo sacctmgr -P show user format=User,DefaultAccount
sudo sacctmgr -P show qos format=Name,Priority
sudo sacctmgr -P show assoc WOPLimits Cluster=epic \
  format=Account,User,Partition,Fairshare,GrpTRES,QOS,DefaultQOS
scontrol -o show partition
```

剧本的最终审计应通过。按 `Account + User + Partition` 对照每名获准提交者，检查是否多出不限定分区的个人关联。组织账户本身和 Slurm 维护的 `root` 层级要单独看。仓库中的 `nue` 账户应有 `gres/gpu=2` 的并发上限。若授权不符，保持分区关闭并[排查关联](../troubleshooting/13-association-enforcement.md)。

至此还不能提交测试作业。继续[部署 Open OnDemand](bootstrap-ood.md)。在正式开放前，若要重跑 `slurm.yml`，始终带上 `-e slurm_partition_state=INACTIVE`，否则模板会把未指定状态的分区设为 `UP`。
