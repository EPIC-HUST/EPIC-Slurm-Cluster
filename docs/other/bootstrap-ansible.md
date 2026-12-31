---
layout: default
title: Ansible 与首批用户
parent: 首次部署集群
grand_parent: 超级管理员
nav_order: 2
---

# Ansible 与首批用户

## 1. 安装基础软件

**每台主机 · administrator**　安装 SSH 和管理工具，设置时区和时间同步。

{% include deploy/base.md %}

<a id="quota-check"></a>

### 确认配额已开启

安装 `quota` 后，在对应机器查询配额状态。各挂载点应显示 `user quota ... is on`。

```bash
# 控制节点
sudo quotaon -p /
```

```bash
# A100
sudo quotaon -p /home /workspace
```

<a id="node-driver"></a>

**每台 GPU 计算节点**　逐台安装显卡驱动、CUDA 和 Miniconda。下文的“新机”指当前操作的计算节点。

{% include deploy/gpu.md %}

{% include deploy/miniconda.md %}

## 2. 建立部署目录，先更新控制节点解析

**控制节点 · administrator**　安装 Ansible 并克隆仓库。

```bash
sudo apt install ansible-core git apache2-utils openssl sshpass
sudo install -d /srv/epic/repos
cd /srv/epic/repos
sudo git clone https://github.com/epic-hust/EPIC-Slurm-Cluster.git
cd EPIC-Slurm-Cluster/ansible
```

在控制节点的 `ansible/` 目录按本次装机结果修改清单。

- `inventory/hosts.yml` 和 `vars/slurm_partitions.yml` 只保留本次部署的主机和分区。
- `inventory/group_vars/all/network.yml` 填写控制节点和三台计算节点的内网地址。
- 本例仅 A100 有工作盘。确认 `/workspace` 已独立挂载且可写，挂载点为 `root:root 0755`，不要递归修改盘内权限。在 `inventory/host_vars/epic-cluster-compute-a100-01.yml` 设置以下两项，允许本机所有启用账号共享包缓存。

```yaml
workspace_enabled: true
workspace_shared_cache_enabled: true
```

在控制节点发布主机名映射。

```bash
sudo ansible-playbook playbooks/cluster_hosts.yml --limit controllers
```

汇总应显示 `failed=0`、`unreachable=0`。

<a id="node-ssh"></a>

## 3. 初始化计算节点的管理员权限

**控制节点 · administrator**　生成 SSH 密钥。保存路径和密钥口令均直接回车，使用默认路径和空口令。

```bash
ssh-keygen -t ed25519
```

逐台操作，将两处 `epic-cluster-compute-example-01` 换成当前节点名。

{% include deploy/admin-access.md %}

**控制节点**　全部节点配置完成后，同步主机名映射。

```bash
sudo ansible-playbook playbooks/cluster_hosts.yml --limit compute_nodes
```

## 4. 准备站点政策和 Vault

在 `vars/administrators.yml` 指定首任超级管理员。

```yaml
epic_superadministrators: [opslead]
epic_operators: []
epic_deployment_repository: /srv/epic/repos/EPIC-Slurm-Cluster
```

在 `vars/slurm_qos.yml` 设置 `project_qos_users: []`。

创建管理组和私有目录。将仓库自带的加密文件移到私有目录。

```bash
sudo install -d -m 0700 /root/epic-first
sudo groupadd --force epic-operators
sudo groupadd --force epic-superadmins
sudo mv -n vars/secrets.yml /root/epic-first/upstream-vault.yml
```

生成数据库密码，再创建本站的加密文件。按提示设置 Vault 解锁口令。

```bash
openssl rand -hex 32
sudo ansible-vault create vars/secrets.yml
```

编辑器中写入 `slurmdbd_storage_password: '刚生成的64位十六进制值'`，保存并退出。

## 5. 从零建立首批清单

以下示例创建超级管理员 `opslead` 和普通账号 `smoketest`。

**`/root/epic-first/users.yml`** 用户 UID 和个人组 GID 从 10000 开始，项目组 GID 从 20000 开始，使用未占用的编号。这里两人都能使用门户，只有 `opslead` 能通过受管密钥直连 A100。`smoketest` 没有任何计算节点的直接 SSH 权限。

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

## 6. 部署用户、工作目录和 SSH

在控制节点保存首批用户清单。完成第 6 章的首次全量部署前，暂停修改用户。

```bash
sudo install -m 0600 /srv/epic/registry/registry.yml /root/epic-first/users-frozen.yml
sudoedit /root/epic-first/first.yml
```

在 `first.yml` 中写入以下内容。

{% raw %}
```yaml
epic_registry: "{{ lookup('ansible.builtin.file', '/root/epic-first/users-frozen.yml') | from_yaml }}"
```
{% endraw %}

在控制节点通过 `-e @/root/epic-first/first.yml` 指定首批清单，部署用户和 SSH 授权。

```bash
sudo ansible-playbook playbooks/users.yml -e @/root/epic-first/first.yml
sudo ansible-playbook playbooks/ssh_access.yml -e @/root/epic-first/first.yml
sudo ansible all -m command -a 'id smoketest'
```

四台机器上的 `smoketest` 应为 UID 和 GID `10001`，SSH 剧本应无失败。

<a id="init-workspace"></a>

### 验证工作盘初始化

{% include deploy/workspace.md %}

继续[安装 Slurm](bootstrap-slurm.md)。
