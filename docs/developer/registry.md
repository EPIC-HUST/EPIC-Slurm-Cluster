---
layout: default
title: 用户清单初始化与迁移
parent: 超级管理员
nav_order: 8
---

# 用户清单初始化与迁移

接手已有集群时，先分清两份文件。`registry.yml` 是管理员最近保存的清单，可能还有未发布的修改。`applied.yml` 记录上一次成功部署的配置，后续部署会和它比较，找出需要处理的差异。这份记录叫**部署基线**。

在控制节点执行 `cd /srv/epic/repos/EPIC-Slurm-Cluster`，按现有清单格式选择操作。

| 现场情况 | 选择 |
| --- | --- |
| 保留着 `registry.json` 或混合的新旧文件 | 先[迁移 JSON](#migrate)，同名内容冲突时先查明来源。 |
| 只有 YAML 清单，`registry.yml` 和 `applied.yml` 都有 | 日常开通和授权直接走[用户管理](../admin/index.md)。交接时可[核对状态和权限](#核对结果)，必要时用 `migrate` 修复访问控制列表（ACL）。 |
| 只有 `registry.yml`，还没有部署基线 | 先查 `history.jsonl` 和部署记录。确认是首次导入后，从[核对首次部署](#first-deploy)继续。曾经成功部署过的机器请先[找回基线](backup-recovery.md)。 |
| 旧版集群只有仓库中的用户表和分区授权 | [从旧版变量导入](#init) |
| 全新集群，还没有用户表 | 按[Ansible 与首批用户](../other/bootstrap-ansible.md)创建首批身份，完成各服务初始化后再建立部署基线。 |

<a id="migrate"></a>

## 迁移 JSON 或修复权限

```bash
sudo /usr/bin/python3 -I tools/epic_user.py migrate
```

输出应包含 `YAML registry ready`。旧 JSON 保存在 `/srv/epic/registry-json-backup/`。

<a id="init"></a>

## 从旧版变量导入

将同一旧提交的 `ansible/vars/users.yml` 和 `ansible/vars/slurm_partitions.yml` 放入 `/root/epic-legacy`。

```bash
sudo /usr/bin/python3 -I tools/epic_user.py init /root/epic-legacy
sudo /usr/bin/python3 -I tools/epic_user.py validate
```

`Imported` 显示导入人数。若线上配置与旧清单完全一致，可在 `init` 末尾加 `--adopt` 直接建立基线，跳过首次部署。

<a id="first-deploy"></a>

### 核对首次部署

```bash
sudo /usr/bin/python3 -I tools/epic_user.py plan --full
sudo /usr/bin/python3 -I tools/epic_user.py check --full
sudo /usr/bin/python3 -I tools/epic_user.py apply --full
```

## 核对结果

```bash
sudo /usr/bin/python3 -I tools/epic_user.py plan
getfacl -cp /srv/epic/registry /srv/epic/registry/registry.yml
```

已生效的变更应从计划中消失。两个管理组对清单应有读权限、无写权限。
