---
layout: default
title: 超级管理员操作
parent: 开发者文档
nav_order: 6
---

# 超级管理员操作

本页面向 `epic-superadmins` 成员，负责系统安装、凭据、管理员权限、首次初始化、完整站点收敛和紧急恢复。日常业务管理员请使用[管理员文档](../admin/index.md)，不要把本页命令加入业务管理员的固定权限范围。

## 权限边界

超级管理员负责：

- 安装和升级 Slurm、MUNGE、MariaDB、SlurmDBD、Prometheus、Grafana、OOD、Docker 和 GPU exporter；
- 管理 Ansible Vault、数据库密码、部署密钥和 BMC 凭据；
- 管理 `epic-superadmins`、`epic-operators` 和 `/etc/sudoers.d/epic-operators`；
- 首次初始化网络、NFS、文件系统配额和控制节点；
- 执行 `site.yml`、数据库迁移和紧急回滚。

部署仓库的 Git 更新和直接执行 Ansible 由超级管理员负责。业务管理员使用 `sudo epic-user` 管理普通用户、部署变更和交互式设置普通账户的 OOD 密码。管理员密码由超级管理员核对身份后在控制节点单独处理。

### 从旧版管理员权限切换

1. 由超级管理员备份旧清单、更新经过审核的部署仓库并完成[用户清单迁移](02-ansible.md#registry)。确保业务管理员无法写入部署仓库及上级目录。
2. 运行下方的管理员工作包。安装 `epic-user` 后，该工作包使用 `visudo` 校验并替换 `/etc/sudoers.d/epic-operators`，同时撤销旧 Git、Ansible 和通配密码编辑授权。仅更新仓库不会改变线上 sudoers。
3. 对普通业务管理员执行 `sudo -l -U <用户名>`，确认只授予 `/usr/local/sbin/epic-user`，并排查用户直接获得的授权和其他 sudo 组。检查普通管理员无法编辑部署脚本。Slurm 的 Operator 权限独立管理。

## 新增节点

新增计算节点前，使用[新增节点 Checklist](07-add-node-checklist.md)逐项确认主机准备、仓库声明、分阶段部署、作业验收和回退条件。节点通过验收并完成交接记录前，不要将其作为可用资源开放给普通用户。

<a id="epic-user-ui"></a>

## 安装 OOD 用户管理页面

应用源码位于 `apps/epic_users/`。它通过 OOD Passenger 以当前登录用户的 Linux 身份运行，使用控制节点的系统 Python 和 PyYAML。无需计算节点、Slurm 作业、数据库或额外监听端口。

完整的 `administrators.yml` 包含这个应用。若控制节点已安装 OOD 和 `epic-user`，两组管理员、ACL 和 YAML 清单均已就绪，可在更新部署仓库后发布页面、配套 sudoers 规则和首页入口。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible-playbook playbooks/administrators.yml --tags epic_user_ui --check
sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible-playbook playbooks/administrators.yml --tags epic_user_ui
```

如果只需更新已有的 Dashboard，在上述目录中运行以下命令即可。该标签发布 `/var/www/ood/public/epic/` 下的静态资源、首页组件、`/etc/ood/config/ondemand.d/epic.yml`、仓库管理的三条公告和 Job Composer 的 `apps/myjobs/env`，并启用节点快照定时器。不会重装用户管理应用、修改 sudoers 或重启所有人的 Web Server。

```bash
sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible-playbook playbooks/administrators.yml --tags epic_user_dashboard
```

刷新 OOD 首页，在「Pinned Apps」中查找「User Management」。若仍未显示，用「Help → Restart Web Server」重启自己的 Web Server 后再检查。全新站点首次运行 `ood.yml` 时生成首页配置。

Dashboard 默认使用深色主题。用户可在导航栏选择 System、Light 或 Dark。浏览器通过同源的 `localStorage` 保存选择，用户管理页面沿用这个设置。公告样式覆盖使用 Dashboard 布局的页面。Job Composer 在 OOD 4.2.6 中单独渲染，使用自己的浅色导航和 EPIC 标志。独立应用及远程桌面有各自的主题。

首页的 `dashboard_layout` 首行显示应用和磁盘配额，随后依次是固定全宽的 Node Status、My Jobs、原生交互会话和 MOTD。配额条表示已使用比例，节点条表示剩余比例。公告保留原生确认操作。

控制节点的 `epic-ood-nodes.timer` 每 30 秒启动一次短任务，读取 `/srv/epic/registry/applied.yml`，查询一次 `scontrol --oneliner show nodes`。只保留当前用户有 SSH 或 Slurm 授权的计算节点，停用或过期账户收到空列表。每份快照原子发布到 `/run/epic-ood-nodes/<UID>.json`，属主为 root、属组为用户私有主组、权限为 0640。PUN 按有效 UID 读取，核对用户名并拒绝超过 90 秒的快照。用户清单和作业信息不会发布到公共静态目录。

GPU 余量按整卡等价值计算。总卡数减去整卡占用，再减去已分配分片数除以每卡分片数。余量可能分散在多张物理卡上，不保证整卡申请立即启动。CPU 使用 Slurm 的有效数量减去已分配数量。不可调度节点显示零余量，未知数据用横线表示。权限列反映已部署的授权，延后节点的本地 SSH 配置可能仍需补同步。

可见页面每 30 秒刷新一次。节点优先使用 OOD 的组件路由，未启用时使用 `custom_pages` 中的 `epic_nodes`。My Jobs 请求当前用户的 Active Jobs JSON，保留原生页面的详情和取消操作。升级 OOD 后检查作业字段和筛选参数。节点数据不可用时先检查 `systemctl status epic-ood-nodes.timer` 和 `sudo journalctl -u epic-ood-nodes.service -n 30`。

升级 OOD 后，分别在有会话和无会话时检查首页，确认普通用户和管理员各自的应用可见性、启动链接、连接与取消按钮、公告和状态刷新。检查明暗主题下的导航、表单和文件列表。若样式失配，可从 `ondemand.yml.j2` 移除 `custom_css_files` 和 `custom_javascript_files` 后重新发布 Dashboard，原生组件和链接仍保留。

应用目录由 root 管理，通过所属组和 ACL 对两类管理员开放。应用还检查当前进程的有效身份、实时组成员和仓库中的管理员名单。新增或撤销组成员后需重启对应用户的 OOD Web Server，刷新组权限。应用更新只标记自身的 Passenger 重启文件。

页面按管理员的只读权限读取 YAML、历史和仓库策略，通过 `sudo -n /usr/local/sbin/epic-user` 保存。超级管理员的免密范围包括带 `--revision` 的 `add`、`edit`、`renew`、`disable`、`enable` 和受限的 `web-deploy` 入口。该授权也适用于终端。CLI 在锁内校验版本，并依据 sudo 调用者和管理员配置检查权限。请用 `sudo -l -U <用户名>` 核对本机其他 sudoers 规则。

网页只接受日常的增量计划、检查和部署。CLI 使用控制节点的 `systemd-run` 启动一次性任务，不需要常驻服务。实际执行前会重新检查清单、基线、到期与重试范围以及延后主机。部署要求同一管理员最近一次检查成功且计划一致。任务状态保存在 `/srv/epic/registry/web-deploy.yml`。出错时按页面给出的单元名执行 `sudo journalctl -u epic-user-web-<任务编号>.service`。检查运行期间关闭网页再打开，核对进度和操作人。任免、初始化、迁移、全量校准、密码和基础设施操作仍用终端。

对管理员账户，仅允许超级管理员使用 `edit` 修改受管用户组、记账账户及计算节点授权。网页与终端遵循同一规则。`epic-operators` 和 `epic-superadmins` 不能加入清单中的 `access_groups`。任免仍须更新管理员配置并运行完整的管理员剧本。调整资源权限时照常通过 `epic-user plan`、`check`、`apply` 部署。

测试时用两类管理员分别检查页面，用普通账户确认无法访问。用同一测试用户打开两个窗口，在一个窗口保存后尝试从旧窗口提交，确认旧版本被拒绝。检查「待部署」和 `sudo epic-user plan`，确认测试修改仅保存在清单中。正式执行 `apply` 前先恢复不需要的测试变更。

## 管理员权限收敛

管理员名单位于 `ansible/vars/administrators.yml`，用户身份必须先通过 `epic-user` 部署到控制节点。新增或撤销管理员时：

1. 先使用 `epic-user` 将用户设为永久有效并部署，再修改并合并管理员清单；
2. 保留被撤销管理员的用户条目；
3. 运行管理员工作包检查和部署；
4. 用户重新登录，使新的 Linux 组成员关系生效；
5. 如果用户离开集群，再单独处理身份和 SSH 权限。

```bash
sudo /usr/bin/env \
  ANSIBLE_CONFIG=/srv/epic/repos/EPIC-Slurm-Cluster/ansible/ansible.cfg \
  /usr/bin/ansible-playbook \
  /srv/epic/repos/EPIC-Slurm-Cluster/ansible/playbooks/administrators.yml \
  --check

sudo /usr/bin/env \
  ANSIBLE_CONFIG=/srv/epic/repos/EPIC-Slurm-Cluster/ansible/ansible.cfg \
  /usr/bin/ansible-playbook \
  /srv/epic/repos/EPIC-Slurm-Cluster/ansible/playbooks/administrators.yml
```

SlurmDB 权限由同一工作包收敛：`epic_superadministrators` 获得
`AdminLevel=Administrator`，`epic_operators` 获得 `AdminLevel=Operator`，其余受管
用户设为 `AdminLevel=None`。如果用户名同时出现在两个管理员名单中，超级管理员
权限优先。

## 软件和凭据

新增 Ubuntu GPU 计算节点时，Slurm、MUNGE、Docker、NVIDIA Container Toolkit 和 exporter 的安装命令见[计算节点环境安装](08-compute-node-environment.md)。

软件安装必须先检查候选版本和模拟结果，确认不会替换 Slurm、MUNGE、驱动或内核。MariaDB 和 SlurmDBD 使用 Ansible Vault 保存密码：

```bash
sudo apt update
apt-cache policy mariadb-server slurmdbd
sudo apt-get --simulate install mariadb-server slurmdbd
openssl rand -hex 32
ansible-vault create ansible/vars/secrets.yml
```

软件安装完成后，再由 `slurmdbd.yml` 配置数据库和服务。`/etc/slurm/slurmdbd.conf` 必须是 `slurm:slurm 0600`，MariaDB 只监听控制节点本机。

硬件维护需要通过堡垒机访问 BMC。账户和密码独立于集群用户体系：

```bash
ssh -N -L 8443:192.168.100.2:443 maintain@222.20.76.74
```

浏览器打开 `https://localhost:8443`。BMC 密码不写入仓库或 Ansible 变量。

Prometheus、Grafana、OOD、node_exporter、nvitop-exporter 和 DCGM Exporter 同样遵循“软件手工安装，Ansible 管理配置”的边界。Ansible 不应隐式安装 NVIDIA 驱动、Docker runtime 或跨发行版软件包。

## 首次部署顺序

完整站点收敛的依赖顺序如下：

1. 手工准备主机、身份、Slurm、MUNGE、软件包和运行时；
2. `users.yml`：同步身份；
3. `ssh_access.yml`：生成和分发受管 SSH key；
4. `slurmdbd.yml`：配置 MariaDB/SlurmDBD；
5. `slurm_associations.yml`：创建 Account、QoS 和分区 Association；
6. `administrators.yml`：配置管理员权限；
7. `slurm.yml`：最后开启记账连接、Association 强制和声明的公平份额与预留策略；
8. `grafana.yml`、`monitoring.yml`：配置监控和展示；
9. `ood.yml`：最后发布门户、IAPP 和 Remote Files；
10. `disk_quotas.yml`：发布已初始化文件系统的配额策略。

在启用 `AccountingStorageEnforce` 前，必须确认 SlurmDBD、Account、用户和分区 Association 已完整建立。数据库和授权状态不完整时不要继续执行后续阶段。

## 完整站点收敛

`site.yml` 会连续修改多个子系统，只在变更窗口内由超级管理员执行：

```bash
ansible-playbook ansible/playbooks/site.yml --syntax-check
ansible-playbook ansible/playbooks/site.yml --check --diff
ansible-playbook ansible/playbooks/site.yml
```

通常优先使用单个工作包，便于审阅变更和定位故障。完整站点运行前确认仓库干净、Vault 可解锁、数据库可用，且控制节点和计算节点均能通过 Ansible 连接。

## 紧急恢复

Association 强制导致正常用户无法提交时，使用[故障手册：Association 强制恢复](../troubleshooting/13-association-enforcement.md)。

## 超级管理员日常检查

```bash
scontrol ping
sinfo -N -l
scontrol show partition
squeue
sacctmgr ping
sshare --all --long
systemctl is-active mariadb slurmdbd slurmctld
systemctl is-active prometheus grafana-server apache2
```

详细的架构决策记录位于 `docs/superpowers/specs/`；它们用于解释设计取舍，不替代本页的操作顺序。
