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
sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible-playbook playbooks/ood.yml
```

汇总中各主机应显示 `failed=0`、`unreachable=0`。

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
| 1 | `users.yml` → `ssh_access.yml` | 用户和组的数字身份一致，受管公钥只发到已授权主机。 |
| 2 | `slurmdbd.yml` | 已准备数据库与 Vault，控制器正常，`sacctmgr ping` 能连接记账服务。 |
| 3 | `slurm_associations.yml` | 已登记集群 `epic`，账户、QoS 和目标分区关联符合预期。 |
| 4 | `administrators.yml` | 管理组、sudoers 和 Slurm 管理级别一致，保留可用的超管入口。 |
| 5 | `slurm.yml` | 发布调度和权限策略后，已获授权的普通账户仍能提交。 |
| 6 | `grafana.yml` → `monitoring.yml` | Grafana 可用，Prometheus 能采集预期目标。 |
| 7 | `ood.yml` → `disk_quotas.yml` | 门户能启动应用，计算节点能访问会话目录，配额报告能刷新。 |
