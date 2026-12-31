---
layout: default
title: 新增计算节点
parent: 系统运维
nav_order: 3
---

<a id="新增节点-checklist"></a>

# 新增计算节点

从一台装好 Ubuntu 的 GPU 服务器开始，做到普通用户能在网页上选中这台机器，并通过 Slurm 提交作业。当前集群为每台计算节点设置一个同名分区。接入时先关闭这个分区，等测试通过再给其他用户授权。

**准备三个操作位置。** 新机用来装软件和核实硬件，开发机用来改 Git 仓库，控制节点用 Ansible 把仓库里的配置发到服务器。下文把 Ansible 执行的一组任务称为「剧本」。

打开[各节点维护状态](12-node-maintenance.md)找到这台机器。没有记录就先[新建维护页](12-node-maintenance.md#给新主机增加维护页)。把已确认的参数和待核实的项目分开写。照下表往下做，卡在哪一步，就把它记在该机维护页上。

| 任务 | 在哪里做 | 完成标志 |
| --- | --- | --- |
| [1. 确认机器和网络](#identify-node) | 新机控制台 | 主机名、业务网卡和固定租约一致，管理员能提权 |
| [2. 安装基础环境，记录硬件](#prepare-node) | 控制节点、新机 | 现有集群正常，已取得 SSH 指纹、Slurm 版本、CPU、内存和显卡信息 |
| [3.1–3.4 登记主机和分区](#3-仓库声明) | 开发机 | 四份配置已核对，新分区的初始状态写为 `INACTIVE`（关闭） |
| [3.5–3.8 接通管理员 SSH 和内网解析](#first-access) | 控制节点 | 正式仓库版本正确，免密提权成功，节点之间能按名字找到对方 |
| [3.9 联调运行环境](#runtime) | 新机、控制节点 | 认证、存储、GPU、监控和网页应用检查通过 |
| [4. 分阶段部署](#4-分阶段部署) | 控制节点 | 全部节点可连接，新机已注册，分区仍关闭 |
| [5. 验收](#5-验收) | 控制节点、网页门户 | 测试账号的 CPU、GPU 作业和网页会话都能在新机运行 |
| [6. 回退或交接](#handover) | 控制节点、开发机 | 临时授权已恢复，失败时停止接单，成功后更新服务器页面 |

命令用 Bash，开发机可用 Git Bash。**每次只执行当前小步，检查结果后再继续。** 《计算节点环境安装》会用两次。第一次完成基础安装就回来[记录硬件和指纹](#record-hardware)，第二次等管理 SSH 和内网解析都接通后再继续。

<a id="identify-node"></a>

## 1. 先确认登录的是哪台机器

**新机控制台 · administrator**　找出业务网卡的 IPv4 地址，按网卡名找到对应的 MAC 地址。保留控制台，直到新的 SSH 会话也能提权。若机器有 BMC（带外管理接口），它的地址只用于远程管理，不能填作 Ansible 的连接地址。

```bash
hostname -s
ip -4 -br address
ip -br link
ip -4 route show default
getent passwd administrator
sudo -v
```

核对[固定租约和网关](11-network-address-plan.md#地址分配)。**记下业务 IP 和 MAC**，后面要用它们确认连接目标。管理员家目录应是 `/home/administrator`，`sudo -v` 应成功。对不上就停在控制台，先查网口、账号和租约。

把 `hostname -s` 与确定的短主机名核对。命名格式为 `epic-cluster-compute-<型号>-<序号>`。如果已经一致，跳过下一块。**只在新装的目标机上、确认新名字未被占用后**，才改名。

```bash
read -rp '已确认的新机短主机名：' node
[[ "$node" =~ ^epic-cluster-compute-[a-z0-9-]+$ ]] && sudo hostnamectl set-hostname "$node"
hostname -s
```

若 `/etc/hosts` 仍把旧名绑定到 `127.0.1.1`，用 `sudoedit /etc/hosts` 核对并更新该旧名，保留 `localhost`。重启后复查短主机名。后面所有文件和命令都用同一个名字，换 IP 时保留名称。

<a id="prepare-node"></a>

## 2. 取得登记所需的实测值

**控制节点 · administrator**　和负责人约好维护窗口、回退版本、测试账号及其 Slurm Account（记账账户）。记录计划开放时间和凭据保管人。先检查现有集群。

```bash
scontrol ping
sacctmgr ping
sacctmgr show cluster Name=epic
squeue
sudo epic-user plan
```

前两条都应有 `is UP`，第三条能查到 `epic`。若有未完成的用户部署或无关改动，先处理，避免测试时一起发布。

**新机 · administrator**　按[计算节点环境安装](08-compute-node-environment.md)完成第 1、2 节。基础环境、驱动和 CUDA 都已就绪时，直接从[安装 Slurm 执行端](08-compute-node-environment.md#slurm-packages)开始。做到 `slurmd -C` 能输出硬件信息就回到这里，先不做 MUNGE 联调。

<a id="record-hardware"></a>

### 记录硬件和 SSH 指纹

**新机控制台 · administrator**　保留下面的输出。第 3.3 节要用硬件实测值，第 3.7 节要用 `SHA256:…` 核对 SSH 主机指纹。

```bash
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
lscpu
free -m
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
slurmd -V
slurmd -C
nvidia-smi -L
```

确认 Slurm 版本与集群兼容，CPU 拓扑和内存与系统信息相符，物理卡数量与装机记录一致。缺命令、卡数不符或查不到指纹时先修复。

<a id="3-仓库声明"></a>

## 3. 登记新机，接通管理网络

这一节要让集群知道四件事。新机归哪一组，用哪个地址，能分配多少资源，用户提交作业时选哪个分区。第 3.1 至 3.4 节各改一个文件。提交后再到控制节点同步配置、接通管理网络。

**开发机 · 你的开发账号**　从仓库根目录进入 `ansible/`。以下路径都相对这个目录。先核对当前分支和已有改动。

```bash
cd ansible
git status --short --branch
read -rp '输入新机 hostname -s 的结果：' node
printf '主机变量文件：inventory/host_vars/%s.yml\n' "$node"
```

**下面四个配置片段用虚构的 `epic-cluster-compute-example-01` 示范。** 请把示例名全部换成刚才输入的主机名。先按服务器页面确认接入方式，受控节点通过 Slurm 申请 GPU，自由节点允许普通 SSH 任务与 Slurm 作业共用机器。

### 3.1 在主机清单里加两行

打开 `inventory/hosts.yml`。在 `all → children` 下已有的两个组中，各加一行主机名，和同组旧机器对齐。下面只展示插入位置，**保留旧机器和它们的设置，不要重复创建组**。

```yaml
    controlled_compute_nodes:
      hosts:
        epic-cluster-compute-example-01:
    gpu_nodes:
      hosts:
        epic-cluster-compute-example-01:
```

第一组表示受控节点。如果确认是自由节点，改放 `free_compute_nodes`，第 3.4 节也改为 `free`。第二组开启 GPU 监控。当前 Slurm 模板和注册检查要求每台计算节点有 GPU，纯 CPU 节点不能直接套用本例。

### 3.2 让机器名指向业务网口

在 `inventory/group_vars/all/network.yml` 已有的 `cluster_network_hosts` 下追加新机，保留其他条目。**`192.168.77.49` 仅示意地址格式，不代表已分配或可用。** 换成第 1 节核实的内网业务地址。尚未取得内网固定租约时，先完成地址分配。

```yaml
cluster_network_hosts:
  epic-cluster-compute-example-01: 192.168.77.49
```

这一步只是写入仓库。要等控制节点更新 `/etc/hosts`，才能用新机名连 SSH。

### 3.3 把硬件输出填进新文件

新建刚才打印出的 `inventory/host_vars/<主机名>.yml`。**下面的数字全是假设，不能直接拿去部署。** 假如 `slurmd -C` 的输出包含这些字段：

```text
CPUs=32 Boards=1 SocketsPerBoard=1 CoresPerSocket=16 ThreadsPerCore=2 RealMemory=128000
```

前五个字段按顺序填入下方前五行，检查 `1 × 1 × 16 × 2 = 32`。假设给系统留 2000 MB，就填 `128000 − 2000 = 126000`。假设 `nvidia-smi -L` 列出一张物理卡，管理员同意每卡分两份共享额度（shard），则整卡计费为 1，每份为 0.5。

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

后半段是调度、计费和网页显示策略，须和负责人确认。按需另加 `disk_quotas`，先确认磁盘和配额方案。**保留最后一行**，省略时模板默认 `UP`，会提前开放分区。此处只改新机文件。

### 3.4 登记同名分区并提交审核

在 `vars/slurm_partitions.yml` 的 `slurm_partitions:` 列表末尾追加：

```yaml
  - name: epic-cluster-compute-example-01
    host: epic-cluster-compute-example-01
    management_class: controlled
```

沿用已有账户和服务等级（QoS）时，无需改 `vars/slurm_accounts.yml` 和 `vars/slurm_qos.yml`。核对四份文件里拼写完全一致，再检查即将提交的内容。

```bash
git add -- inventory/hosts.yml inventory/group_vars/all/network.yml \
  "inventory/host_vars/$node.yml" vars/slurm_partitions.yml
git diff --cached --check
git diff --cached
```

只应包含本次四个文件的改动。看到旧节点被删、硬件仍用假值或无关修改就停下。**仅当你在 `main`、改动已审核且有权直接推送时**，可执行：

```bash
git commit -m "Register $node with an inactive Slurm partition"
git push origin main
git rev-parse HEAD
```

无直接推送权限时，走仓库的分支审核流程。确认改动已进入远端 `main`，记下 **main 上审核通过的完整提交号**。推送失败时不要强推。

<a id="first-access"></a>

### 3.5 同步控制节点的正式仓库

**控制节点 · administrator**　先查部署仓库和 Git 目录归谁所有。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
stat -c '%U %n' .. ../.git
```

两行都是 `administrator` 时直接照下面执行。都是 `root` 时，给本节每条 `git` 命令加 `sudo`。其他情况先找仓库所有者核实。记录旧提交号，供回退使用。

```bash
git remote -v
git status --short --branch
git rev-parse HEAD
```

确认远端是 `EPIC-HUST/EPIC-Slurm-Cluster`，本地在 `main` 且工作区干净，再取回变更。

```bash
git fetch origin main
git log --oneline HEAD..origin/main
git diff --stat HEAD origin/main
git rev-parse origin/main
```

只有远端提交号与审核记录一致、全部待引入变更都已确认，才执行下面两行。若分支分叉或最终 `HEAD` 不符，停止发布。

```bash
git merge --ff-only origin/main
git rev-parse HEAD
```

### 3.6 先让控制节点认得新机名

**控制节点 · administrator**　保持在同一个 Bash 终端。输入新机的实际短主机名，从正式仓库读取对应的业务地址。两个快捷函数分别用于运行剧本和检查连接。换终端后重新执行这一块。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
read -rp '输入新机 hostname -s 的结果：' node
node_ip=$(/usr/bin/python3 - "$node" <<'PY'
import sys, yaml
with open("inventory/group_vars/all/network.yml") as f:
    print(yaml.safe_load(f)["cluster_network_hosts"][sys.argv[1]])
PY
)
printf '目标：%s  业务地址：%s\n' "$node" "$node_ip"
epic_playbook() (
  cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible || exit 1
  sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible-playbook "$@"
)
epic_ping() (
  cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible || exit 1
  sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible "$1" -m ping
)
```

**对照第 1 节记录的主机名和业务 IP，两项都要一致。** 读取失败或地址为空就停下。下面用 `--limit` 限定目标，`--list-hosts` 只列出目标，`--check --diff` 预览改动。

```bash
epic_playbook playbooks/bootstrap.yml --limit "$node" --list-hosts
epic_playbook playbooks/cluster_hosts.yml --limit controllers --check --diff
```

第一条只能列出新机。第二条只改控制节点的主机名映射，确认旧地址没有误删后执行：

```bash
epic_playbook playbooks/cluster_hosts.yml --limit controllers
getent ahostsv4 "$node"
```

结果可有多行，第一列必须全是刚才核实的 `$node_ip`。为空、出现回环地址或其他 IP 时，核对正式仓库版本和 `network.yml`，先别输新机密码。

### 3.7 核对两次 SSH 指纹，再安装管理员公钥

**控制节点 · administrator**　你手动运行 SSH 时用自己的信任记录，Ansible 由本地 root 运行，另有一份记录。下面两条**逐条执行**，远端都登录 `administrator`。每次提示时，先与第 2 节记录的 ED25519 指纹逐字比较，完全一致才输入 `yes` 和新机密码。指纹变化或主机名不符就停下，保留控制台核查。

```bash
ssh -o HostKeyAlgorithms=ssh-ed25519 "administrator@$node" hostname -s
sudo -H ssh -o HostKeyAlgorithms=ssh-ed25519 "administrator@$node" hostname -s
```

两次都应返回与 `$node` 完全一致的短主机名。下一步 `-kK` 会分别提示新机 SSH 和 sudo 密码。已有免密登录和免密 sudo 时省略 `-kK`。沿用控制节点已有的管理密钥，不需要 `ssh-copy-id`。

```bash
epic_playbook playbooks/bootstrap.yml --limit "$node" -kK --check --diff
```

预览只涉及新机管理员的 SSH 和 sudo 配置，且 `failed=0`、`unreachable=0` 时，正式执行：

```bash
epic_playbook playbooks/bootstrap.yml --limit "$node" -kK
```

再开一条独立连接验证，并复查剧本。

```bash
ssh -o BatchMode=yes -o ControlPath=none "administrator@$node" 'hostname -s && sudo -n id -u'
epic_playbook playbooks/bootstrap.yml --limit "$node" --check
epic_ping "$node"
```

应依次看到正确主机名和 `0`、`changed=0`、`pong`。失败时先检查控制节点管理密钥、主机名和提权权限，不要扩大目标范围。

### 3.8 让内网计算节点也认得彼此

**控制节点 · administrator**　从正式仓库的内网映射表提取计算节点名单，先检查这一次会改哪些机器。

```bash
nodes=$(/usr/bin/python3 - <<'PY'
import yaml
with open("inventory/group_vars/all/network.yml") as f:
    hosts = yaml.safe_load(f)["cluster_network_hosts"]
print(",".join(name for name in hosts if name.startswith("epic-cluster-compute-")))
PY
)
printf '待同步的计算节点：%s\n' "$nodes"
epic_playbook playbooks/cluster_hosts.yml --limit "${nodes:?未读到计算节点}" --list-hosts
```

两份名单应一致，包含新机和所有已登记内网地址的计算节点。名单为空、漏机器或多出机器时停下核对 `network.yml` 和 `inventory/hosts.yml`。确认后再检查连接和差异。

```bash
epic_ping "$nodes"
epic_playbook playbooks/cluster_hosts.yml --limit "$nodes" --check --diff
```

每台都返回 `pong` 且差异只有预期的地址映射，才执行：

```bash
epic_playbook playbooks/cluster_hosts.yml --limit "$nodes"
epic_playbook playbooks/cluster_hosts.yml --limit "controllers,$nodes" --check --diff
ssh "administrator@$node" 'getent ahostsv4 epic-cluster-controller-01'
```

正式剧本会逐机核对所有映射。复查应全部 `changed=0`，最后一条只应查到 `192.168.77.251`。这两个接入剧本都需单独执行，`site.yml` 不包含它们。不要给多台目标统一指定同一个 `ansible_host`。

<a id="runtime"></a>

### 3.9 装好运行环境，再注册到 Slurm

**新机和控制节点 · administrator**　从[管理员登录后的运行环境安装](08-compute-node-environment.md#after-access)继续。做到以下各项都能确认，再进入第 4 节。

- 两端能按主机名互查，MUNGE（集群身份认证服务）双向解码均为 `Success`。Slurm 日志和工作目录已备好。
- 本地 `/home` 和需要的 `/workspace` 已核对。有配额时已初始化文件系统配额。为网页门户 Open OnDemand（OOD）自动挂载保留空的 `/srv/epic/ood`。
- GPU、容器、DCGM 监控镜像摘要、监控采集程序和四个 OOD 应用入口都已检查。

按[目标服务器的维护页](12-node-maintenance.md)核对 GPU 访问策略。保留带外控制台，先确认管理员能完成 GPU 和容器检查，再处理普通登录会话。

- **受控节点**需要单独配置普通 SSH 会话的设备限制。加入 `controlled_compute_nodes` 不会自动安装规则。按本机维护页配置后，另开 SSH 会话确认管理员能提权，并用 `sudo systemd-run --pty --slice=system.slice nvidia-smi -L` 验证维护时可见全部卡。策略未落实时保持 `INACTIVE`，不开放普通用户 SSH。
- **自由节点**允许普通 SSH 会话使用 GPU。核对本机的共享规则，在第 5 节分别验证已授权的普通登录和 Slurm 作业。

## 4. 分阶段部署

**控制节点 · administrator**　沿用第 3.6 节的终端。共享配置会发到所有节点，包括未列入内网映射表的机器。先列出完整目标，再检查新机和全体连接。

```bash
epic_playbook playbooks/slurm.yml --list-hosts
epic_ping "$node"
epic_ping all
sudo epic-user validate
squeue
```

**每台都要返回 `pong`，用户清单校验通过，维护窗口允许影响现有作业和网页会话。** 若有机器无法连接，先停下。用 `getent ahostsv4` 加上报错的主机名，对照[该机维护页](12-node-maintenance.md)核对实际地址和管理路径。恢复后重新检查全部连接，不能用 `--limit "$node"` 绕过共享配置发布。

下面**每次只做一行**。先执行预览列，检查目标和变更。确认无异常才执行同一行的正式命令。看完最右列再进入下一行。任何 `failed` 或 `unreachable` 非零都要停下。单独运行的用户相关剧本读取已发布的 `applied.yml`。

| 步骤 | 预览 | 正式执行 | 通过标志 |
| --- | --- | --- | --- |
| 1 同步身份 | `epic_playbook playbooks/users.yml --limit "$node" --check` | `epic_playbook playbooks/users.yml --limit "$node"` | 新机用户及私有组的 UID/GID 正确。[编号冲突时停下](../troubleshooting/14-identity-conflict.md)。 |
| 2 同步 SSH | `epic_playbook playbooks/ssh_access.yml --limit "controllers,$node" --check` | `epic_playbook playbooks/ssh_access.yml --limit "controllers,$node"` | 控制节点提供公钥，新机仅接受已授权用户。[缺用户时先查身份](../troubleshooting/15-ssh-preflight.md)。 |
| 3 核对记账 | `epic_playbook playbooks/slurm_associations.yml --check` | `epic_playbook playbooks/slurm_associations.yml` | 已有账户、QoS 和分区授权正确，无需重配 MariaDB。 |
| 4 注册节点 | `epic_playbook playbooks/slurm.yml --check --diff` | `epic_playbook playbooks/slurm.yml` | 控制节点和所有计算节点收到共享配置。立即执行第 5.1 节核对注册和分区状态。 |
| 5 监控 | `epic_playbook playbooks/monitoring.yml --check` | `epic_playbook playbooks/monitoring.yml` | Prometheus 能采集新机数据。如需改 Grafana，单独预览并发布 `playbooks/grafana.yml`。 |
| 6 网页门户 | `epic_playbook playbooks/ood.yml --check` | `epic_playbook playbooks/ood.yml` | 控制节点更新 NFS 共享，计算节点通过运行时检查并自动挂载，应用和菜单已发布。 |
| 7 磁盘配额 | `epic_playbook playbooks/disk_quotas.yml --limit "$node" --check` | `epic_playbook playbooks/disk_quotas.yml --limit "$node"` | 仅声明 `disk_quotas` 时执行，检查限额、宽限期和采集任务。 |

Slurm 配置变化可能触发控制器重读配置或重启计算节点的 `slurmd`。注册异常时先查[节点状态和日志](../troubleshooting/12-node-state.md)，不要反复重启整个集群。

## 5. 验收

### 5.1 分区还关着时，核对资源

**控制节点 · administrator**　注册后立即检查，全部部署完成后再确认一次。

```bash
sinfo -N -l
scontrol show node "$node"
scontrol show partition "$node"
sudo sacctmgr show association where Cluster=epic Partition="$node" format=User,Account,Partition
```

检查 `CPUTot`、`RealMemory` 和 `Gres`。按第 3.3 节假设，示例是 `gpu:1,shard:2`，实际总份数等于卡数乘每卡份数。节点不能有 `INVALID_REG`、`DOWN` 或未解释的 `DRAIN`。同名分区应只指向新机，`State=INACTIVE`。确认第 4 节全部完成后再给测试账号授权。

### 5.2 仅授权测试账号，再打开分区

**控制节点 · administrator**　输入已确认的测试用户名，记录它的原权限和可用记账账户。

```bash
read -rp '测试用户名：' tester
sudo epic-user show "$tester"
```

`--access` 会替换该用户在这台机器上的全部权限。下面只允许提交作业。若还要测普通 SSH 的 GPU 限制，确认本机策略已设置后才改用 `"$node=ssh,slurm"`。

```bash
sudo epic-user edit "$tester" --access "$node=slurm"
sudo epic-user plan
sudo epic-user check
```

只看到预期变更且检查通过，再输入刚检查的用户清单版本号（与 Git 提交号不同）。

```bash
read -rp '已检查的用户清单版本号：' rev
sudo epic-user apply --revision "$rev"
sudo sacctmgr show association where Cluster=epic Partition="$node" format=User,Account,Partition
squeue -p "$node"
```

核对只有预期测试授权，没有其他可提交用户或意外排队作业。**开发机**只把新机文件中的 `slurm_partition_state: INACTIVE` 改为 `slurm_partition_state: UP`，提交审核。**控制节点**按第 3.5 节同步新版本，重新检查全体连接，预览并执行第 4 节表中的第 4 行。用 `scontrol show partition "$node"` 确认 `State=UP`。如仍有维护标记，先查原因再按[维护流程](05-operations.md#slurm-和节点)恢复。

### 5.3 从普通用户能用的入口跑作业

**控制节点 · 测试账号**　另开终端，先确认共享目录存在且可写。没看到 `OK` 就先查 OOD 目录和挂载。

```bash
read -rp '输入已开放测试的分区名（新机短主机名）：' node
scontrol show partition "$node"
work="/srv/epic/ood/users/$USER/ondemand/data/sys"
test -d "$work" && test -w "$work" && echo OK
```

确认分区只指向目标机、状态为 `UP` 且看到了 `OK`。先跑 CPU 作业，核对作业号、主机名和目录。通过后再跑申请一张卡的 GPU 作业，按本机的设备隔离策略核对可见设备。

```bash
srun -p "$node" -t 00:05:00 --chdir="$work" \
  bash -c 'echo "$SLURM_JOB_ID" && hostname -s && pwd && test -w .'
srun -p "$node" -t 00:05:00 --chdir="$work" --gres=gpu:1 \
  bash -c 'echo "$SLURM_JOB_ID $CUDA_VISIBLE_DEVICES" && nvidia-smi -L'
```

- **测试账号**按[共享 GPU 示例](../user/04-shared-resources.md)检查输出文件和 `AllocTRES`（实际分配的资源）。若授予了 SSH，另开普通登录会话验证。受控节点应禁止直接使用 GPU，自由节点按已确认的共享规则验收。
- **测试账号**登录 OOD，选新分区启动一个交互应用，核对主机名、页面访问和关闭会话。未授权用户不应看到该分区选项。
- **新机 · administrator** 运行 `systemctl is-active munge slurmd node_exporter nvitop-exporter nvidia-dcgm-exporter`，各项应为 `active`。确认 Prometheus 和 Grafana 已显示新数据。

<a id="handover"></a>

## 6. 回退与交接

**失败时，控制节点 · administrator**　尚未注册就停在失败步骤。已注册的节点先暂停接收新作业，记录作业号和日志，核对现有任务后再维护。

```bash
sudo scontrol update NodeName="$node" State=DRAIN Reason="acceptance failed"
squeue -w "$node"
```

如已打开分区，将新机的声明改回 `INACTIVE` 并按审核、同步、预览、发布流程恢复。暂停调度不会撤销 SSH 或已开的网页会话，另行检查这些入口。

**成功或撤回都要恢复测试授权。** 若该账号原本没有新机权限，在控制节点的管理员终端执行下面这组命令。原来有权限时，将 `none` 换成记录的原值。

```bash
sudo epic-user edit "$tester" --access "$node=none"
sudo epic-user plan
sudo epic-user check
```

核对后用第 5.2 节的方法输入**新的**版本号并执行 `apply`，再次核对分区授权。

- **决定撤回**时，先核实清单、已部署版本、重试和延后记录均不再引用新机，再撤回仓库配置。直接删除 inventory 会导致清单校验失败。预览并重跑受影响的剧本，复核旧节点、分区与关联，保留 SlurmDBD 历史记录。
- **全部通过**后，按[用户管理](../admin/users.md)正式分配 SSH 和 Slurm 权限，通知可用分区、资源和限制。更新[各节点维护状态](12-node-maintenance.md)，记录版本、软件来源、网络、本机设置和待验证项。交接时附上关键命令、作业号、异常处理、开放时间、负责人和 BMC 凭据保管位置，不写密码或私钥。
