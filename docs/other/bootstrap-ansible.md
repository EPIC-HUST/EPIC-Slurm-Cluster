---
layout: default
title: Ansible 与首批用户
parent: 部署指南
grand_parent: 附录
nav_order: 2
---

# Ansible 与首批用户

[网络验收](bootstrap-network.md)后，先让控制节点能代表管理员在三台计算节点上执行命令，再创建第一批用户。下面以独立新建的站点为例。已有身份或备份的站点按[用户清单初始化与迁移](../developer/registry.md)保留原编号和权限。

## 1. 准备主机

在**每台机器**用初装账号 `administrator` 登录。安装系统更新后若需要重启，先重启并验证网络。启用站点认可的时间同步服务，时钟不同步会让后面的 MUNGE 验证失败。

```bash
sudo apt-get update
sudo apt-get install openssh-server python3 python3-yaml acl quota ca-certificates curl rsync
sudo systemctl enable --now ssh
sudo timedatectl set-timezone Asia/Shanghai
sudo timedatectl set-ntp true
timedatectl status
```

在**计算节点**按 [Ubuntu 驱动安装说明](https://documentation.ubuntu.com/server/how-to/graphics/install-nvidia-drivers/)核对 NVIDIA 支持的分支。下面使用 Ubuntu 推荐的计算驱动。若没有适用候选，先核实 GPU 型号和软件源。使用 Secure Boot 时在控制台完成必要的密钥注册。安装后重启，用 `nvidia-smi -L` 比对实际卡数和 `inventory/host_vars/`。

```bash
sudo apt-get install ubuntu-drivers-common
sudo ubuntu-drivers list --gpgpu
sudo ubuntu-drivers install --gpgpu
```

## 2. 建立部署目录，先更新控制节点解析

从现在开始，除非另有说明，都在**控制节点**以 `administrator` 身份用 Bash 执行。只在控制节点安装 Ansible。仓库内的角色、模板、过滤器和脚本会以 root 权限执行。先核对来源和交接记录里的可信提交号，再使用该版本。示例由 root 持有仓库，后续 Git 命令也由仓库所有者执行。保留普通用户对应用所需非敏感文件的读取权限，不给他们写权限。

```bash
sudo apt-get install ansible-core git apache2-utils openssl
/usr/bin/ansible-playbook --version
/usr/bin/python3 -I -c 'import yaml'
sudo install -d -m 0755 -o root -g root /srv/epic /srv/epic/repos
cd /srv/epic/repos
sudo git clone https://github.com/epic-hust/EPIC-Slurm-Cluster.git
cd EPIC-Slurm-Cluster/ansible
sudo git rev-parse HEAD
sudo git status --short
namei -l "$PWD/../tools/epic_user.py"
sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible-inventory --graph
```

核对 `inventory/group_vars/all/network.yml`。本章按四台机器全部接入内网的新站点演示。仓库当前只登记了控制节点、A100 和 RTX 4070 一号机。部署四台时，先按实际租约补齐二号机的映射并审核，不能照抄历史预留地址。若二号机尚未接入，先完成网络准备，再按四台机器验收。

按[超级管理员操作](../developer/06-superadmin.md#执行命令前)定义 `epic_playbook`，执行[先更新控制节点](../developer/11-network-address-plan.md#cluster-hosts)中的预演和正式命令，使用 `getent ahostsv4` 逐台核对本章三台计算节点。此时只操作本地控制节点，等下一节 SSH 就绪后再更新计算节点。

<a id="node-ssh"></a>

## 3. 初始化计算节点的管理员权限

`playbooks/bootstrap.yml` 是独立的运维入口。它只处理计算节点的 `administrator` 授权、SSH 目录权限及专用 sudo 规则。它不会随 `site.yml` 或用户部署运行。网络、系统依赖、SSH 服务、管理员账号和密码由运维人员准备。计算节点的短主机名须与 inventory 名一致，管理员家目录为 `/home/administrator`，并且已经可以使用 sudo。

控制节点沿用 `inventory/hosts.yml` 指定的管理密钥。仅在首次建设控制节点且两个文件均不存在时生成。若只有一个文件或两者不配对，先恢复原密钥。剧本不会生成或替换已有密钥。

```bash
install -d -m 0700 ~/.ssh
if [[ ! -e ~/.ssh/id_ed25519 && ! -e ~/.ssh/id_ed25519.pub ]]; then
  ssh-keygen -t ed25519 -N '' -f ~/.ssh/id_ed25519
fi
ssh-keygen -lf ~/.ssh/id_ed25519.pub
```

在控制节点通过可信渠道核对计算节点的 SSH 主机指纹，分别登记到实际执行 Ansible 的账号和 `administrator` 的 `known_hosts`。下文的 `epic_playbook` 用 root 执行，所以 root 也需要信任该主机。首次连接可使用交互式 SSH 核对指纹。保持独立的管理会话可用，直到新连接验证通过。

以下示例在控制节点上逐台执行，将 `node` 替换为实际 inventory 名。新节点可用 `-kK` 交互输入 SSH 和 sudo 密码，无需预先执行 `ssh-copy-id`。已有控制节点授权和免密 sudo 的节点去掉 `-kK` 即可。首次使用密码前确认控制节点的 Ansible SSH 插件具备密码提示支持。不要将密码写入仓库或命令行。

```bash
node=epic-cluster-compute-a100-01
epic_playbook playbooks/bootstrap.yml --limit "$node" -kK --check --diff
epic_playbook playbooks/bootstrap.yml --limit "$node" -kK
epic_playbook playbooks/bootstrap.yml --limit "$node"
```

若主机名尚无法解析，可在**只选择一台主机**时追加 `-e ansible_host=已核实的地址`，并核验该地址的主机指纹。切勿将同一地址覆盖到多个目标。

剧本按公钥内容接管原有的单条控制节点授权，使用 `ANSIBLE MANAGED EPIC ADMIN KEY` 标记。保留 RDM、工作站、其他公钥及其限制选项。发现控制节点授权重复、受限、受管密钥不匹配或标记损坏时会停止。换钥需另行审核。管理员的 `.ssh` 和 `authorized_keys` 权限分别设为 0700 和 0600。专用文件 `/etc/sudoers.d/90-epic-administrator` 设为 0440，内容为 `administrator ALL=(root) NOPASSWD: ALL`。该授权等同于完整 root 管理权限，仅给维护账号使用。其他 sudo 规则保持原样。

正式运行会校验完整授权文件和 sudo 策略，最后强制用控制节点密钥新建 SSH 会话，验证主机名和免密提权。重复执行预期为 `changed=0`。预演不验证尚未生效的登录权限。若验证失败，停止处理下一台，用保留的管理会话核查。内容变更时备份保存在原文件旁，文件名带时间戳和 `~`。按需恢复该次备份，恢复 sudo 规则前用 `visudo -cf` 校验，恢复后执行 `visudo -c` 并重新测试独立登录。

### 部署计算节点解析

在同一 Bash 会话继续操作。先核对目标和差异，确认每台机器都会收到完整映射。只在审核通过后执行下一步。

```bash
epic_playbook playbooks/cluster_hosts.yml --limit compute_nodes --check --diff
```

正式同步并按[验收与回退](../developer/11-network-address-plan.md#cluster-hosts)在四台机器上核对全部正反向解析。若某台机器只有 `skipped`，先检查其 inventory 名是否在 `cluster_network_hosts` 里。

```bash
epic_playbook playbooks/cluster_hosts.yml --limit compute_nodes
```

最后验证全体机器的连接和提权。

```bash
sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible all -m ping
sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible all -m command -a 'id -u'
```

图里应有一台本地控制节点和三台计算节点。最后两条命令应分别得到四个 `pong` 和四个 `0`。`UNREACHABLE` 先查解析、指纹、私钥和路由。`Missing sudo password` 查上一步的免密提权设置。不要为消除错误而跳过节点。

| 改动对象 | 从 `ansible/` 看对应位置 | 生效方式 |
| --- | --- | --- |
| 节点、硬件和本地限额 | `inventory/hosts.yml`、`inventory/host_vars/` | 对应基础设施剧本 |
| 内网主机名与 IPv4 地址 | `inventory/group_vars/all/network.yml` | 独立运行 `playbooks/cluster_hosts.yml` |
| 站点服务参数 | `inventory/group_vars/all/` | 渲染对应角色下的模板 |
| 管理员、Account、QoS、分区拓扑 | `vars/administrators.yml`、`vars/slurm_accounts.yml`、`vars/slurm_qos.yml`、`vars/slurm_partitions.yml` | 管理员、关联及调度剧本 |
| 用户、组和逐节点权限 | `/srv/epic/registry/registry.yml` | 首次通过 `init` 导入，日常通过 `epic-user` 或网页维护 |

阅读一次具体操作可从 `playbooks/users.yml` 进入 `roles/identity/tasks/main.yml`，沿着预检、计划和执行任务看。所有节点先读本机用户和组，发现同名异号或同号异名就停止。执行阶段先建私有组和访问组，再建用户，最后精确同步受管组成员。`ssh_access.yml` 另行负责生成密钥和分发公钥。

## 4. 准备站点政策和 Vault

以下用 `opslead` 代表已核实的首任超管，`smoketest` 代表普通验收账号。**仅独立新站点**用 `sudoedit vars/administrators.yml` 将名单替换为以下内容。同步将 `vars/slurm_qos.yml` 中的 `project_qos_users` 整个列表改为 `project_qos_users: []`，保留其余定义。替换姓名时连同后续清单、主目录和授权一起替换。原集群恢复时使用审核过的真实名单。

```yaml
epic_superadministrators: [opslead]
epic_operators: []
epic_deployment_repository: /srv/epic/repos/EPIC-Slurm-Cluster
```

```bash
sudo install -d -m 0700 /root/epic-first
sudo groupadd --force epic-operators
sudo groupadd --force epic-superadmins
sudo git diff -- vars/administrators.yml vars/slurm_qos.yml
```

**恢复原服务**时用交接的 Vault 口令解锁原 `vars/secrets.yml`，与原数据库配套。**独立空库**需要自己的密码。仓库已带加密文件，在新站点先将该密文保存在未占用的私有路径，再创建本地 Vault。仅在私密终端执行，不开录屏、不把密码放进参数或日志。

```bash
sudo mv -n vars/secrets.yml /root/epic-first/upstream-vault.yml
openssl rand -hex 32
sudo /usr/bin/ansible-vault create vars/secrets.yml
```

编辑器中只写一项 `slurmdbd_storage_password: '生成的64位小写十六进制值'`，保存退出。Vault 解锁口令另行生成、分开保管。用 `sudo /usr/bin/ansible-vault view vars/secrets.yml >/dev/null` 验证可以解锁。站点政策和密文现在是本地修改，单独加密备份，更新仓库前逐项合并。不要让上游文件覆盖站点配置。参见 [Ansible Vault](https://docs.ansible.com/ansible/latest/vault_guide/vault_using_encrypted_content.html)。

## 5. 从零建立首批清单

`init` 接收一个包含两份 YAML 的目录。这是一次性导入接口。请用 `sudoedit` 在 `/root/epic-first/` 下写下面两个文件，**不要覆盖仓库中同名的变量文件**。导入后工具把两种授权按主机合并，以后不再编辑这两份输入。

**`/root/epic-first/users.yml`** 按[编号规则](../id_table_example.md)分配尚未占用的编号。这里两人都能使用门户，只有 `opslead` 能通过受管密钥直连 A100。`smoketest` 没有任何计算节点的直接 SSH 权限。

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

确认 `/srv/epic/registry/` 没有旧清单、快照或未完成的部署。仅在空站点运行一次 `init`，**不要加 `--adopt`**。此时工具尚未安装到系统路径，直接调用受保护仓库的脚本。

```bash
sudo /usr/bin/python3 -I ../tools/epic_user.py init /root/epic-first
sudo /usr/bin/python3 -I ../tools/epic_user.py validate
sudo /usr/bin/python3 -I ../tools/epic_user.py plan --full
sudo getfacl /srv/epic/registry/registry.yml
```

预期导入两人。首次计划的 SSH 列表包含全部主机，表示每台都要检查和清理受管密钥。实际允许的登录范围看每人的 `access`。此时只生成了待部署的 `registry.yml` 和管理记录，尚无 `applied.yml`。若提示缺少管理员，检查 `administrators.yml` 两份名单是否都在首批用户内。若提示分区不符，逐项比对 inventory、仓库分区名和导入文件。

<a id="first"></a>

## 6. 只部署身份和 SSH

将审核过的清单冻结在私有目录。用 `sudo install -m 0600 /srv/epic/registry/registry.yml /root/epic-first/users-frozen.yml` 复制一次，再用 `sudoedit /root/epic-first/first.yml` 写入以下一行。到第六章建立基线前暂停一切用户编辑。

{% raw %}
```yaml
epic_registry: "{{ lookup('ansible.builtin.file', '/root/epic-first/users-frozen.yml') | from_yaml }}"
```
{% endraw %}

在控制节点 Bash 中定义两个函数。重连后只需重新定义函数。`epic_playbook` 运行常规剧本，`epic_first` 额外传入冻结的 `epic_registry`，覆盖 `vars/users.yml` 默认的基线读取。用户和授权仍由仓库过滤器展开。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
epic_playbook() (
  cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible || exit 1
  sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible-playbook "$@"
)
epic_first() {
  epic_playbook -e @/root/epic-first/first.yml "$@"
}
epic_first playbooks/users.yml --check
```

每次先看检查结果，确认范围和预期一致再执行下一条。若报[身份冲突](../troubleshooting/14-identity-conflict.md)，先核对原有文件归属。SSH 检查依赖真实存在的身份，必须等第一条成功。

```bash
epic_first playbooks/users.yml
epic_first playbooks/ssh_access.yml --check
epic_first playbooks/ssh_access.yml
sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible all -m command -a 'id smoketest'
sudo -Hu opslead ssh -o BatchMode=yes epic-cluster-compute-a100-01 'id; hostname'
```

四台机器的 `smoketest` 都应为 UID/GID 10001，最后一条应以 `opslead` 身份返回 A100 的主机名。`~/.ssh/epic_cluster_ed25519` 私钥留在控制节点的用户家目录。剧本只管理 `authorized_keys` 中标记的密钥块，已有个人密钥需要另行核查。

此处先停下。`check --full` 会访问尚未安装的服务。下一步[配置 Slurm 与记账服务](bootstrap-slurm.md)。
