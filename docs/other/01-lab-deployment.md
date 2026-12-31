---
layout: default
title: 发布一次更新
parent: 超级管理员
nav_order: 5
---

<a id="实验室部署操作"></a>

# 发布一次更新

以更新已有集群的 JupyterLab 表单为例。命令在控制节点执行。

<a id="部署前"></a>
<a id="deploy-revision"></a>
<a id="核对控制节点的部署版本"></a>
<a id="site-changes"></a>

## 1. 同步仓库

在部署仓库的 `main` 分支上，以仓库所有者身份执行。站点单独维护的网络、管理员名单和 Vault 文件沿用本站配置。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
git pull --ff-only origin main
git log -1 --oneline
```

最后一条应显示本次发布的提交。

<a id="检查目标机器"></a>
<a id="以更新-ood-应用为例"></a>

## 2. 发布门户

```bash
sudo ansible-playbook playbooks/ood.yml
```

汇总中各主机应显示 `failed=0`、`unreachable=0`。

### 临时跳过一台计算节点

例如 4070-02 正在迁移，发布 Slurm 时在控制节点的 `ansible/` 目录执行下面的命令。第一条只列出目标。确认列表包含控制节点和要更新的计算节点，再执行第二条。

```bash
sudo ansible-playbook playbooks/slurm.yml --limit 'all:!epic-cluster-compute-rtx4070-02' --list-hosts
sudo ansible-playbook playbooks/slurm.yml --limit 'all:!epic-cluster-compute-rtx4070-02'
```

本次只向列出的主机分发文件，Slurm 只验收选中的计算节点和同名分区。被跳过的节点仍在集群配置里，调度状态也不会因此变成维护状态。若要暂停接单，先安排[节点维护](../developer/05-operations.md#maintenance)。

| 发布内容 | 使用 `--limit` 时保留什么 |
| --- | --- |
| Slurm | 保留控制节点，负责重新加载配置和验收。只选计算节点会跳过这两步。 |
| SSH 公钥 | 包含 `controllers`，供计算节点读取公钥。例如 `--limit controllers,epic-cluster-compute-3090-01`。 |
| 监控和门户 | 逐条命令指定范围。Prometheus 仍保留所有目标，OOD 仍导出给全部计算节点。控制节点要能解析 NFS 导出表里的主机名。 |
| 账号变更 | `epic-user` 有独立的延后和恢复记录，见[延后离线节点](../admin/index.md#离线节点的延后与恢复)。 |

机器恢复后，去掉 `--limit`，重跑之前跳过它的剧本。确认恢复节点出现在汇总中，且 `failed=0`、`unreachable=0`。

<a id="最小验收"></a>

## 3. 查看发布结果

打开 **Pinned Apps → JupyterLab**，确认新表单显示修改后的选项。

<a id="rollback"></a>

## 恢复上一版

在仓库中还原本次改动的模板，提交后按上面的步骤同步并发布。刷新 JupyterLab 表单，确认原选项已恢复。

<a id="一次部署顺序"></a>

## 涉及多个组件时按什么顺序发布

| 顺序 | `playbooks/` 下的剧本 | 下一步之前要确认的结果 |
| --- | --- | --- |
| 1 | `users.yml` → `ssh_access.yml` | 用户和组的数字身份一致，启用 `workspace` 的节点已准备工作目录，受管公钥只发到已授权主机。 |
| 2 | `slurmdbd.yml` | 已准备数据库与 Vault，控制器正常，`sacctmgr ping` 能连接记账服务。 |
| 3 | `slurm_associations.yml` | 已登记集群 `epic`，账户、QoS 和目标分区关联符合预期。 |
| 4 | `administrators.yml` | 管理组、sudoers 和 Slurm 管理级别一致，保留可用的超管入口。 |
| 5 | `slurm.yml` | 发布调度和权限策略后，已获授权的普通账户仍能提交。 |
| 6 | `grafana.yml` → `monitoring.yml` | Grafana 可用，Prometheus 能采集预期目标。 |
| 7 | `ood.yml` → `disk_quotas.yml` | 门户能启动应用，计算节点能访问会话目录，配额报告能刷新。 |
