---
layout: default
title: 超级管理员操作
parent: 系统运维
nav_order: 2
---

# 超级管理员操作

先确定你要改什么。普通用户的开通、续期、授权和 OOD 密码由[业务管理员](../admin/users.md)通过网页或 `sudo epic-user` 处理。任免管理员、更新部署仓库、运行 Ansible、管理 Vault 和恢复系统，需要超级管理员权限。

| 今天的任务 | 从哪里开始 |
| --- | --- |
| 旧系统升级，尚未建立 YAML 部署基线 | [首次部署顺序](#首次部署顺序)和[用户清单迁移](registry.md) |
| 任免管理员或收回旧版权限 | [管理员权限收敛](#管理员权限收敛) |
| 只更新用户管理页面或 OOD 首页 | [按标签发布](#epic-user-ui) |
| 维护现有站点或处理事故 | [日常检查](#超级管理员日常检查)、[完整站点收敛](#完整站点收敛)、[紧急恢复](#紧急恢复) |

## 权限边界

`ansible/vars/administrators.yml` 声明两份名单。`administrators.yml` 剧本在控制节点同步 Linux 组和 sudoers，同时用 `sacctmgr` 设置 SlurmDB 的 `AdminLevel`。

| 名单 | Linux 组 | sudoers 模板授予的权限 | Slurm 管理级别 |
| --- | --- | --- | --- |
| `epic_superadministrators` | `epic-superadmins` | 完整 sudo，部分网页操作免密 | `Administrator` |
| `epic_operators` | `epic-operators` | 免密运行 `/usr/local/sbin/epic-user` | `Operator` |
| 其他受管用户 | 不属于上述两组 | 此模板不授权 | `None` |

两份名单重叠时，Slurm 取 `Administrator`。Linux 组分别同步，因此还要检查两组授权的叠加效果。管理员密码由超级管理员核对身份后在控制节点单独处理。管理员账号的受管附加组、记账账户和计算节点权限只允许超级管理员通过 `edit` 调整。

### 执行命令前

若按[部署指南](../other/bootstrap-ansible.md)由 root 持有仓库，下方两条 Git 命令请用 `sudo git status --short` 和 `sudo git rev-parse HEAD`。不要为绕过所有权检查而信任任意目录。

以下剧本在**控制节点**执行。用超级管理员账户进入已审核的部署仓库，检查当前版本、本地修改、目录权限和 inventory。`sudo` 运行的程序会读取这里的脚本与配置，业务管理员不能对仓库或上级目录有写权限。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
git status --short
git rev-parse HEAD
namei -l "$PWD/../tools/epic_user.py"
sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible-inventory --graph
```

先在当前 Bash 会话里定义下列函数。后面的 `epic_playbook` 都指这个函数，它会进入固定部署目录，用指定的 Ansible 配置以 root 运行剧本。

```bash
epic_playbook() (
  cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible || exit 1
  sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible-playbook "$@"
)
```

控制节点使用本机连接，计算节点默认通过 `administrator` 和 `/home/administrator/.ssh/id_ed25519` 登录。确认执行身份信任正确的主机密钥、能连接并提权，保持 `host_key_checking` 开启。遇到意外的目标、工作区修改或指纹变化，先核实来源。

## 首次部署顺序

**先看 `/srv/epic/registry/` 里有什么。** 单独运行的身份、SSH、Association、管理员、OOD 和配额剧本读取 `applied.yml`。`registry.yml` 可能还包含尚未部署的变更。`site.yml` 不能替你生成首次部署基线。
{: .pg-warn }

| 现状 | 做法 |
| --- | --- |
| 已有 `applied.yml` | 用 `sudo epic-user plan` 核对待部署、重试和延后范围。直接运行基础设施剧本不会按这个计划跳过离线机器。 |
| 只有 `registry.yml`，没有部署基线 | 先确认是否为首次导入或部署中断，核对操作历史。按[迁移流程](registry.md)检查并完成首次全量部署。 |
| 仍在使用 JSON，或有旧版 Ansible 用户清单 | 先备份。JSON 走 `migrate`，首次导入旧清单才用 `init`。已有清单不要重新初始化。 |
| 新装机器，没有旧清单或可恢复的基线 | 从[部署指南](../other/03-development-records.md)开始，按[首批用户示例](../other/bootstrap-ansible.md)核对新站点身份，完成服务验收后再生成基线。 |

旧集群首次导入前，先确认两类管理员组已存在、`setfacl` 可用、系统 Python 能导入 PyYAML。`init` 会写管理员只读 ACL。没有安装 `epic-user` 时，按[迁移页](registry.md)使用仓库脚本。只有已核实旧清单与线上状态一致，才可用 `--adopt` 建立基线。

未采用 `--adopt` 时，首次 `check --full` 和 `apply --full` 走 `user_onboarding.yml`。该流程会同步身份、SSH、记账授权、用户配额和 OOD 用户文件。先确认下列条件。

1. MUNGE 和已有 Slurm 控制器正常，`sacctmgr ping` 返回 `is UP`。运行 `sacctmgr show cluster Name=epic` 能看到 `epic`。Association 预检在检查模式下也会读取这条记录。
2. 目标机器上的身份和 UID/GID 可同步。声明了 `disk_quotas` 的文件系统已开启用户配额。控制节点已有 OOD 的配置目录、应用运行环境和共享目录基础。
3. 确认完整部署范围、离线节点和重试计划。成功后核对 `applied.yml`，再安装管理员命令和授权。

**空数据库需要单独处理。** `slurmdbd.yml` 配置本地数据库与守护进程，最后还会检查已有的 `slurmctld`。`slurm.yml` 虽包含补登记集群的任务，但同一次运行也会写入 `AccountingStorageEnforce=limits,qos`，而 `site.yml` 在它之前就要核对 Association。若缺少 `epic` 记录，请先核实数据库指向、备份和恢复方案，再单独完成集群登记。确认 Account、QoS 和用户分区关联齐全后再启用强制检查。
{: .pg-note }

## 管理员权限收敛

1. **任命**。先通过 `epic-user` 把用户设为永久有效并部署，确认已在控制节点建立身份。然后更新部署仓库中的管理员名单。
2. **撤销**。只从相应管理员名单移除，核对另一份名单。保留受管用户记录，以便剧本撤销组成员和 Slurm 权限。若用户离开集群，撤权完成后再单独停用账户。
3. **部署**。保持一条已验证的超级管理员恢复通道。先检查，再核对预期修改，最后执行完整管理员剧本。

```bash
epic_playbook playbooks/administrators.yml --check
```

确认名单、应用 ACL 和 sudoers 变更后，运行 `epic_playbook playbooks/administrators.yml`。该剧本会安装 `epic-user`、用户管理应用和 `epic-user-expire.timer`。到期检查按北京时间每天 00:05 运行。正式执行后再核实 Slurm 权限，检查模式会跳过实际的 `sacctmgr modify`。把下方 `exampleuser` 换成被调整的账号。

```bash
getent group epic-superadmins epic-operators
sudo visudo -cf /etc/sudoers.d/epic-operators
sudo -l -U exampleuser
sudo sacctmgr show user Name=exampleuser format=User,AdminLevel
systemctl status epic-user-expire.timer --no-pager
```

让该用户重新登录并重启自己的 OOD Web Server，确认菜单和实际操作权限都已更新。撤权时还要检查遗留会话、直接授权和其他 sudo 组。

### 从旧版管理员权限切换

备份清单，按[迁移说明](registry.md)完成基线校验，再运行上面的完整管理员剧本。它会通过 `visudo` 校验并替换 `/etc/sudoers.d/epic-operators`。只更新 Git 仓库，旧 sudoers 仍然有效。

检查普通业务管理员的 `sudo -l -U` 输出。应该只看到受管的 `epic-user` 入口。若仍有 Git、Ansible 或通配 `htpasswd` 权限，请定位并清理其他授权来源。Slurm 的 `Operator` 权限需要单独核实。

<a id="epic-user-ui"></a>

## 安装 OOD 用户管理页面

`apps/epic_users/` 由 OOD Passenger 以当前用户身份在控制节点运行，依赖系统 Python 和 PyYAML。应用本身无需计算节点、Slurm 作业、独立数据库或额外端口。执行部署时仍需访问目标机器与 SlurmDBD。

首次安装用完整管理员剧本。若 OOD、`epic-user`、两类管理员组、ACL 和 YAML 清单均已就绪，可按下表选择。每次先做检查，确认后去掉 `--check` 再运行同一条命令。

| 更新范围 | 检查命令 |
| --- | --- |
| 用户管理应用、配套 sudoers 和已有首页入口 | `epic_playbook playbooks/administrators.yml --tags epic_user_ui --check` |
| 只刷新已有 Dashboard | `epic_playbook playbooks/administrators.yml --tags epic_user_dashboard --check` |

用户管理应用由 root 维护，目录所属组和 ACL 对两类管理员开放。应用检查进程身份、实时组成员与仓库名单。更新应用只标记自身的 Passenger 重启文件。刷新首页，在 **Pinned Apps** 查找 **User Management**。若未出现，使用 **Help → Restart Web Server** 重启自己的 Web Server。

### 检查保存和部署权限

页面通过管理员的只读权限读取 YAML、历史和策略，通过 `sudo -n /usr/local/sbin/epic-user` 保存。超级管理员免密入口限于带 `--revision` 的 `add`、`edit`、`renew`、`disable`、`enable` 和受限的 `web-deploy`。这些规则也适用于终端。CLI 在文件锁内重新检查版本和操作人。

用两类管理员分别验证页面，再确认普通用户无法访问。用两个窗口打开同一测试用户，在一个窗口保存，再从另一个窗口提交，旧版本应被拒绝。核对「待部署」和 `sudo epic-user plan`，恢复不需要的测试变更后再部署。

网页只处理增量部署。控制节点用 `systemd-run` 启动一次性任务。执行前会核对清单、基线、到期与重试范围、延后主机，要求同一管理员最近一次检查成功且计划一致。关闭页面后可以重新打开查看操作人和进度。任务状态在 `/srv/epic/registry/web-deploy.yml`，按页面给出的单元名查看 `sudo journalctl -u epic-user-web-<任务编号>.service`。首次迁移、全量部署、任免、密码和基础设施操作仍在终端完成。

<a id="dashboard"></a>

### 验收 Dashboard 和节点快照

首页标签发布 `/var/www/ood/public/epic/` 下的静态资源、首页组件、`/etc/ood/config/ondemand.d/epic.yml`、三条公告和 Job Composer 的 `apps/myjobs/env`，并启用节点快照定时器。它只更新已有的 EPIC 首页。全新站点由 `ood.yml` 建立首页配置。

- **显示和操作**。首行是应用和磁盘配额，随后是全宽的 Node Status、My Jobs、交互会话和 MOTD。检查有、无会话时的启动、连接、取消按钮和公告确认。首页默认深色，可选 System、Light 或 Dark。用户管理页面沿用浏览器保存在同源 `localStorage` 中的选择。OOD 4.2.6 的 Job Composer 使用独立浅色导航和 EPIC 标志，独立应用与远程桌面也有自己的主题。
- **数据口径**。配额条显示已用比例，节点条显示剩余比例。CPU 余量为 Slurm 有效数量减去已分配数量。GPU 余量为总卡数减去已分配整卡数，再减去已分配 shard 数除以每卡份数。分散的空闲份额未必能拼成可申请的整卡。不可调度节点显示零，未知数据用横线表示。
- **可见范围**。定时器每 30 秒读取 `applied.yml` 并执行一次 `scontrol --oneliner show nodes`。用户只看到有 SSH 或 Slurm 权限的节点，停用或过期账户得到空列表。延后节点的本地 SSH 配置可能尚未同步。
- **快照权限**。`/run/epic-ood-nodes/<UID>.json` 原子更新，属主为 root，属组为用户私有主组，权限 `0640`。个人 Web Server 按有效 UID 读取，核对用户名，拒绝超过 90 秒的快照。不要将清单或作业信息发布到公共静态目录。

可见页面每 30 秒刷新一次。节点状态异常时，先查定时器和采集日志，再查 OOD 组件路由以及备用的 `custom_pages/epic_nodes`。My Jobs 使用当前用户的 Active Jobs JSON，升级后检查字段、筛选参数和原生详情、取消入口。

```bash
systemctl status epic-ood-nodes.timer --no-pager
sudo journalctl -u epic-ood-nodes.service -n 30
```

升级后也要检查明暗主题下的导航、表单和文件列表。若自定义样式失配，可审阅 `ondemand.yml.j2`，暂时移除 `custom_css_files` 和 `custom_javascript_files` 后重新发布 Dashboard，保留原生组件和链接。

## 软件和凭据

软件和驱动由超级管理员预装，Ansible 管理配置、服务和应用发布。安装前先检查候选版本并模拟，避免替换集群正在使用的 Slurm、MUNGE、驱动或内核。以下只检查数据库组件。

```bash
sudo apt-get update
apt-cache policy mariadb-server slurmdbd
sudo apt-get --simulate install mariadb-server slurmdbd
```

`slurmdbd.yml` 读取加密的 `vars/secrets.yml`。已有 Vault 文件如需修改，使用 `sudo /usr/bin/ansible-vault edit vars/secrets.yml`，不要重新创建或随意轮换密码。仅在新建独立配置、确认文件不存在时，参照 `vars/secrets.example.yml` 使用 `sudo /usr/bin/ansible-vault create vars/secrets.yml`。`slurmdbd_storage_password` 要求 64 位小写十六进制值，可在私密终端用 `openssl rand -hex 32` 生成。Vault 解锁口令和数据库密码分开保管，日志、截图和仓库中都不能出现明文。

部署数据库配置之前备份数据库并确认已有控制器可用。`epic_playbook playbooks/slurmdbd.yml --ask-vault-pass --check` 通过并审阅后再去掉 `--check`。正式运行可能重启服务。确认 MariaDB 仅在本机监听，`/etc/slurm/slurmdbd.conf` 为 `slurm:slurm 0600`，再检查 `sacctmgr ping`。Vault 解锁方式见 [Ansible 文档](https://docs.ansible.com/ansible/latest/vault_guide/vault_using_encrypted_content.html)。

## 新增节点

按[新增节点清单](07-add-node-checklist.md)准备主机和[运行环境](08-compute-node-environment.md)。需要带外维护时先核实 [BMC 入口](05-operations.md#bmc)。只在验收通过后开放普通用户权限。

## 完整站点收敛

`site.yml` 适用于已具备部署基线和服务基础的集群。优先单独执行本次涉及的剧本。确需全站变更时，在维护窗口内确认仓库版本和尚未部署的用户变更，备份数据库和重要配置，确认 Vault 可解锁、所有主机可达。

| 顺序 | `playbooks/` 下的剧本 | 进入下一步前检查 |
| --- | --- | --- |
| 1–2 | `users.yml` → `ssh_access.yml` | 先同步身份，再分发 SSH 公钥。 |
| 3–4 | `slurmdbd.yml` → `slurm_associations.yml` | MariaDB、SlurmDBD 和已有集群记录可用。检查 Account、QoS 和每个分区的授权。 |
| 5–6 | `administrators.yml` → `slurm.yml` | 管理员组、sudoers 和 Slurm 管理级别正确，再启用记账强制、公平份额和预留策略。 |
| 7–8 | `grafana.yml` → `monitoring.yml` | Grafana 和 Prometheus 正常，检查 exporter 目标。 |
| 9–10 | `ood.yml` → `disk_quotas.yml` | 检查共享会话、应用和 Remote Files，再核实本地配额与采集报告。 |

```bash
epic_playbook playbooks/site.yml --ask-vault-pass --syntax-check
epic_playbook playbooks/site.yml --ask-vault-pass --check
```

检查模式不会真正建立身份、登记集群或启动所有服务，不能验证依赖前一步实际变更的结果。若需逐步验收，按表分开运行。确认整个范围可一次执行后，运行 `epic_playbook playbooks/site.yml --ask-vault-pass`。整体运行会连续修改多个系统，中途失败不会自动回滚。

## 超级管理员日常检查

按[服务巡检](05-operations.md)检查控制器、记账、队列、存储和门户。调度优先级异常时加查 `sshare --all --long`，对照账户与用户的实际使用情况。

## 紧急恢复

停止后续发布，记录最后成功的剧本、失败主机和配置版本。核对已发生的变更，恢复受影响的配置或数据后再单独验证该服务。若启用 Association 强制后正常用户无法提交，按[授权故障手册](../troubleshooting/13-association-enforcement.md)处理。不要为修复单个账户而删除记账数据库。
