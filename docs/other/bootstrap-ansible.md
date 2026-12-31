---
layout: default
title: Ansible 与首批用户
parent: 部署指南
grand_parent: 超级管理员
nav_order: 2
---

# Ansible 与首批用户

## 1. 安装基础软件

**每台主机 · administrator**　安装 SSH 和管理工具，设置时区和时间同步。

```bash
sudo apt-get update
sudo apt-get install openssh-server python3 python3-yaml acl quota ca-certificates curl rsync
sudo systemctl enable --now ssh
sudo timedatectl set-timezone Asia/Shanghai
sudo timedatectl set-ntp true
systemctl is-active ssh
timedatectl show -p NTPSynchronized
```

应显示 `active` 和 `NTPSynchronized=yes`。控制节点和 A100 的[配额状态](bootstrap-acceptance.md#quota-check)应为 `on`。

<a id="node-driver"></a>

**计算节点**　安装显卡驱动后重启。重新登录运行 `nvidia-smi -L`，应列出本机显卡。

```bash
sudo apt-get install ubuntu-drivers-common
sudo ubuntu-drivers install --gpgpu && sudo reboot
```

## 2. 建立部署目录，先更新控制节点解析

**控制节点 · administrator**　安装 Ansible 并克隆仓库。

```bash
sudo apt-get install ansible-core git apache2-utils openssl sshpass
sudo install -d -m 0755 -o root -g root /srv/epic /srv/epic/repos
cd /srv/epic/repos
sudo git clone https://github.com/epic-hust/EPIC-Slurm-Cluster.git
cd EPIC-Slurm-Cluster/ansible
```

在 `inventory/group_vars/all/network.yml` 中填写三台计算节点的实际固定租约，补入 RTX4070-02。按[控制节点命令](../developer/06-superadmin.md#执行命令前)定义 `epic_playbook`，发布主机名映射。

```bash
epic_playbook playbooks/cluster_hosts.yml --limit controllers
```

剧本会按映射验证解析结果。汇总应显示 `failed=0`、`unreachable=0`。

<a id="node-ssh"></a>

## 3. 初始化计算节点的管理员权限

在控制节点为 `administrator` 创建管理密钥。

```bash
install -d -m 0700 ~/.ssh
ssh-keygen -t ed25519 -N '' -f ~/.ssh/id_ed25519
```

对三台计算节点分别执行以下命令。首次连接时，按目标机的 `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` 输出确认指纹。`-kK` 分别提示输入 SSH 和 sudo 密码。

```bash
node=epic-cluster-compute-a100-01
sudo -H ssh -o HostKeyAlgorithms=ssh-ed25519 "administrator@$node" true
epic_playbook playbooks/bootstrap.yml --limit "$node" -kK
```

剧本最后的免密登录和提权验证应显示 `ok`。随后同步计算节点的主机名映射。

```bash
epic_playbook playbooks/cluster_hosts.yml --limit compute_nodes
```

## 4. 准备站点政策和 Vault

在 `vars/administrators.yml` 指定首任超级管理员。在 `vars/slurm_qos.yml` 设置 `project_qos_users: []`。

```yaml
epic_superadministrators: [opslead]
epic_operators: []
epic_deployment_repository: /srv/epic/repos/EPIC-Slurm-Cluster
```

创建管理组和私有目录，保存仓库自带的密文，为新站点创建 Vault 加密文件。

```bash
sudo install -d -m 0700 /root/epic-first
sudo groupadd --force epic-operators
sudo groupadd --force epic-superadmins
sudo mv -n vars/secrets.yml /root/epic-first/upstream-vault.yml
openssl rand -hex 32
sudo /usr/bin/ansible-vault create vars/secrets.yml
```

编辑器中写入 `slurmdbd_storage_password: '刚生成的64位十六进制值'`。保存后运行 `sudo ansible-vault view vars/secrets.yml >/dev/null`，输入 Vault 口令，应正常退出。

## 5. 从零建立首批清单

以下示例创建超级管理员 `opslead` 和普通账号 `smoketest`。

**`/root/epic-first/users.yml`** 按[编号规则](../admin/index.md#用户与组-id-说明)分配尚未占用的编号。这里两人都能使用门户，只有 `opslead` 能通过受管密钥直连 A100。`smoketest` 没有任何计算节点的直接 SSH 权限。

```yaml
access_groups:
  - {name: EPIC-RL, gid: 20000}
  - {name: CGCL, gid: 20001}
  - {name: MLLMs, gid: 20002}
  - {name: CV3D, gid: 20003}
  - {name: nue, gid: 20004}
cluster_users:
  - name: opslead
    uid: 10000
    gid: 10000
    home: /home/opslead
    shell: /bin/bash
    groups: [EPIC-RL]
    slurm_account: epic-rl
    ssh_access: [epic-cluster-compute-a100-01]
  - name: smoketest
    uid: 10001
    gid: 10001
    home: /home/smoketest
    shell: /bin/bash
    groups: [EPIC-RL]
    slurm_account: epic-rl
    ssh_access: []
```

**`/root/epic-first/slurm_partitions.yml`** 必须逐一对应当前分区。`opslead` 能向三个分区提交作业，`smoketest` 只能向第一台 4070 提交。两人共用一个 Account，故这里按用户名授权，避免给整个 Account 开放分区。

```yaml
slurm_partitions:
  - host: epic-cluster-compute-a100-01
    name: epic-cluster-compute-a100-01
    allowed_accounts: []
    allowed_users: [opslead]
    denied_users: []
  - host: epic-cluster-compute-rtx4070-01
    name: epic-cluster-compute-rtx4070-01
    allowed_accounts: []
    allowed_users: [opslead, smoketest]
    denied_users: []
  - host: epic-cluster-compute-rtx4070-02
    name: epic-cluster-compute-rtx4070-02
    allowed_accounts: []
    allowed_users: [opslead]
    denied_users: []
```

在控制节点导入清单，输出应显示已导入两人。

```bash
sudo /usr/bin/python3 -I ../tools/epic_user.py init /root/epic-first
sudo /usr/bin/python3 -I ../tools/epic_user.py validate
```

<a id="first"></a>

## 6. 只部署身份和 SSH

将审核过的清单冻结在私有目录。用 `sudo install -m 0600 /srv/epic/registry/registry.yml /root/epic-first/users-frozen.yml` 复制一次，再用 `sudoedit /root/epic-first/first.yml` 写入以下一行。到第六章建立基线前暂停一切用户编辑。

{% raw %}
```yaml
epic_registry: "{{ lookup('ansible.builtin.file', '/root/epic-first/users-frozen.yml') | from_yaml }}"
```
{% endraw %}

在控制节点定义 `epic_first`，让后续剧本读取这份清单。

```bash
epic_first() {
  epic_playbook -e @/root/epic-first/first.yml "$@"
}
epic_first playbooks/users.yml
epic_first playbooks/ssh_access.yml
sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible all -m command -a 'id smoketest'
```

四台机器上的 `smoketest` 应为 UID 和 GID `10001`，SSH 剧本应无失败。继续[安装 Slurm](bootstrap-slurm.md)。
