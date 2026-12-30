---
layout: default
title: 实验室部署操作
parent: 附录
nav_order: 2
---

# 实验室部署操作

空机安装请从[部署指南](03-development-records.md)开始。首次启动服务和日常更新的执行顺序不同。

这份清单供超级管理员在**已有运行环境的集群**安排一次变更。只改用户授权时，走[用户管理](../admin/users.md)。接入新机器时，先完成[节点准备](../developer/07-add-node-checklist.md)。首次导入用户清单时，先核对[部署基线](../developer/registry.md)。

## 部署前

先通知受影响的用户，说明服务、时间和影响范围。比如下面这条通知。

> EPIC 计划在周三 19:00 至 19:30 更新网页应用。维护期间门户连接可能短暂中断，请先保存编辑中的文件。有重要任务受影响时请提前联系管理员。完成验证后会另行通知。

<a id="deploy-revision"></a>

### 核对控制节点的部署版本

开发机推送到 GitHub 后，控制节点仍使用本地部署目录中的文件。即使从临时目录运行过剧本，正式仓库也不会随之更新。在**控制节点**用部署仓库所有者的身份检查以下内容。若目录归 root，Git 命令加 `sudo`。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
git remote -v
git status --short --branch
git rev-parse HEAD
```

核对远端仓库为 `EPIC-HUST/EPIC-Slurm-Cluster`，将 `HEAD` 与已审核的提交号比较。若跟踪 `main`、工作区干净且需要更新，先检查待引入的提交。

```bash
git fetch origin main
git log --oneline HEAD..origin/main
git diff --stat HEAD origin/main
```

若 `origin/main` 正好是已审核的版本，在本地 `main` 上执行 `git merge --ff-only origin/main`，再用 `git rev-parse HEAD` 核对并记录实际版本。遇到分叉、未解释的本地修改或远端新增了未审核的提交时，先确认原因，保留现场。

### 检查目标机器

先检查队列和正在运行的作业。若要新增或修复内网解析，按[内网主机名部署顺序](../developer/11-network-address-plan.md#cluster-hosts)单独执行 `cluster_hosts.yml`。控制节点无法解析计算节点时，Ansible 的 `ping` 会在 SSH 连接阶段失败。下方 `site.yml` 的执行顺序不包含这个剧本。

```bash
scontrol ping
sinfo -N -l
squeue
sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible all -m ping
```

确认已备份本次涉及的数据和配置，有可以恢复的上一版本。变更数据库前单独核对数据库备份。`epic-user` 里的延后节点仍在 inventory 中，直接运行基础设施剧本时可能访问这些主机。
{: .pg-warn }

## 一次部署顺序

按变更范围选择剧本。下面按 `ansible/playbooks/site.yml` 的实际导入顺序列出依赖。如果只改一个组件，核实前置条件后执行相应剧本即可。

| 顺序 | `playbooks/` 下的剧本 | 下一步之前要确认的结果 |
| --- | --- | --- |
| 1 | `users.yml` → `ssh_access.yml` | 用户和组的数字身份一致，受管公钥只发到已授权主机。 |
| 2 | `slurmdbd.yml` | 已准备数据库与 Vault，控制器正常，`sacctmgr ping` 能连接记账服务。 |
| 3 | `slurm_associations.yml` | 已登记集群 `epic`，账户、QoS 和目标分区关联符合预期。 |
| 4 | `administrators.yml` | 管理组、sudoers 和 Slurm 管理级别一致，保留可用的超管入口。 |
| 5 | `slurm.yml` | 发布调度和权限策略后，已获授权的普通账户仍能提交。 |
| 6 | `grafana.yml` → `monitoring.yml` | Grafana 可用，Prometheus 能采集预期目标。 |
| 7 | `ood.yml` → `disk_quotas.yml` | 门户能启动应用，计算节点能访问会话目录，配额报告能刷新。 |

启用仓库配置的 `AccountingStorageEnforce=limits,qos` 前，确认账户和分区关联完整。若正常用户被拒，先[核对分区关联](../troubleshooting/13-association-enforcement.md)。发布过程中出现错误，记录失败任务和已生效的阶段，暂停后续步骤。

### 以更新 OOD 应用为例

在上面的 `ansible/` 目录中，先检查剧本语法与计划。此剧本会涉及门户、计算节点的会话挂载和应用发布。若仅需更新现有首页或用户管理页面，可按[标签缩小范围](../developer/06-superadmin.md#epic-user-ui)。

```bash
sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible-playbook playbooks/ood.yml --syntax-check
sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible-playbook playbooks/ood.yml --check --diff
```

检查目标、预计变更以及对现有连接的影响。确认范围后再运行下方命令。其他剧本按表替换文件名。读取加密变量的 `slurmdbd.yml` 和 `site.yml` 需要[提供 Vault 解锁方式](../developer/06-superadmin.md)，不要公开含凭据的差异或日志。

```bash
sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible-playbook playbooks/ood.yml
```

## 最小验收

选与本次改动对应的入口。验证调度时，使用有目标分区权限的普通账户，在控制节点终端运行短作业。把分区改为实际可用的节点。下面第一条应打印目标主机名，第二条会申请一张完整 GPU，仅在需要验证 GPU 时执行。

```bash
srun --partition=epic-cluster-compute-rtx4070-01 --time=00:05:00 hostname
srun --partition=epic-cluster-compute-rtx4070-01 --gres=gpu:1 --time=00:05:00 nvidia-smi -L
```

- 修改门户时，从 OOD 启动受影响的应用，打开连接、执行一项操作并主动结束作业。
- 修改记账时，核对 `sacctmgr ping` 和刚完成的作业记录。修改监控时，查看采集目标和最近一条样本的时间。
- 验证失败时保留作业号、错误日志和当前版本，按[故障排查](../troubleshooting/index.md)定位。恢复配置后再验证原入口，数据库和用户状态需要分别核对。

完成后通知用户哪些服务已恢复、验证过哪些入口、还有哪些限制。未恢复的节点请单独列出。
