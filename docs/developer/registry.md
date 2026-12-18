---
layout: default
title: 用户清单初始化与迁移
parent: 系统运维
nav_order: 8
---

# 用户清单初始化与迁移

全新集群没有用户表时，按[Ansible 与首批用户](../other/bootstrap-ansible.md)创建首批身份，完成各服务初始化后再建立部署基线。

先在控制节点确认 `/srv/epic/registry/` 里有什么。**已有 YAML 清单的集群，日常开通和授权直接走[用户管理](../admin/users.md)。** 更新仓库不需要重新导入用户。

| 现场情况 | 选择 |
| --- | --- |
| 已有 `registry.yml` 和 `applied.yml` | [核对状态和权限](#核对结果)，必要时用 `migrate` 修复 ACL |
| 只有 `registry.yml`，还没有部署基线 | 先查历史和部署记录；确认是首次导入后，从[核对首次部署](#first-deploy)继续 |
| 保留着 `registry.json` 或混合的新旧文件 | [迁移 JSON 或修复权限](#migrate) |
| 旧版集群只有仓库中的用户表和分区授权 | [从旧版变量导入](#init) |

## 操作前

由超级管理员在控制节点操作。把原始资料和现有清单目录备份到仅授权人员能读取的位置。暂停网页编辑和其他部署，避开到期任务的执行时间。检查系统 Python 能加载 PyYAML，已安装 Ansible、`acl` 且存储支持 POSIX ACL。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster
/usr/bin/python3 -I -c 'import yaml'
command -v ansible-playbook setfacl getfacl
getent group epic-operators epic-superadmins
```

新建控制节点若缺管理组，先用 `sudo groupadd --force epic-operators` 和 `sudo groupadd --force epic-superadmins` 建立空组，稍后用管理员剧本同步成员。

<a id="migrate"></a>

## 迁移 JSON 或修复权限

先运行预检。若出现同名文件冲突，核对 JSON、YAML 和备份，确认哪份保留了最新变更。不要为让预检通过而清空目录。

```bash
sudo /usr/bin/python3 -I tools/epic_user.py migrate --check
```

确认预检通过后执行 `sudo /usr/bin/python3 -I tools/epic_user.py migrate`。工具保留版本、部署基线、重试范围和快照，将 YAML 回读核对后，把旧 JSON 按原目录结构移到仅 root 可访问的 `/srv/epic/registry-json-backup/`。操作记录继续追加到 `history.jsonl`。

迁移不调用 Ansible。若迁移中断，排除报错后可以重新预检和运行。已有 YAML 时，同一命令也可以校准目录和文件的只读权限。完成后直接[核对结果](#核对结果)。

<a id="init"></a>

## 从旧版变量导入

在更新部署仓库前，从**同一份旧提交**备份 `ansible/vars/users.yml` 和 `ansible/vars/slurm_partitions.yml`。如果已经更新，可用 `git show <旧提交>:ansible/vars/users.yml` 和同一提交中的分区文件取回原文。保留旧文件名，放进控制节点私有目录，例如 `/root/epic-legacy`。无需复制凭据。

导入会保留原有 SSH 范围，把旧分区的用户与 Account 规则展开为逐用户授权。允许列表命中用户或 Account 即可，拒绝列表优先。若已存在清单或基线，`init` 会拒绝覆盖。

**先决定是否接管已有状态。** 仅在线上身份、公钥和 Slurm 关联均已与旧清单逐项核对一致时，才可在首次 `init` 命令末尾追加 `--adopt`。它直接建立基线和快照，跳过第一次全量校准。无法确认一致时按下方普通流程走。
{: .pg-warn }

```bash
sudo /usr/bin/python3 -I tools/epic_user.py init /root/epic-legacy
sudo /usr/bin/python3 -I tools/epic_user.py validate
```

<a id="first-deploy"></a>

### 核对首次部署

普通导入后还没有 `applied.yml`。先确认目标节点、SlurmDBD、OOD 上下文目录和配额相关基础设施已经准备好。缺少这些服务时，先按[部署准备](../other/02-manual-software-bootstrap.md)核对现场。首次清单导入本身不会安装服务。

```bash
sudo /usr/bin/python3 -I tools/epic_user.py plan --full
sudo /usr/bin/python3 -I tools/epic_user.py check --full
```

核对用户数量、授权、节点和冲突信息后，再执行 `sudo /usr/bin/python3 -I tools/epic_user.py apply --full`。若有离线节点，在计划、检查和部署时始终传入相同的 [`--defer` 参数](../admin/commands.md#检查和部署)。采用 `--adopt` 时直接进入下一节。

## 核对结果

```bash
sudo /usr/bin/python3 -I tools/epic_user.py validate
sudo /usr/bin/python3 -I tools/epic_user.py plan
getfacl -cp /srv/epic/registry /srv/epic/registry/registry.yml
```

- 核对清单版本、待发布内容以及延后和重试范围。迁移前存在的待办可能仍在，先与备份对照。
- 清单目录和 `snapshots/` 为 `0750`，YAML 与操作日志为 `0640`。检查命名 ACL，两个管理组都应能列出并进入目录、读取文件，没有写权限。锁和临时请求仅 root 可读写。
- 按[管理员权限收敛](06-superadmin.md#管理员权限收敛)安装或更新 `epic-user`、sudoers、管理页面及到期定时器。业务管理员不能写部署仓库或其上级目录。
- 恢复管理操作前，用已知账户核对网页和终端显示、OOD 登录与分区授权。若版本相同但某台机器仍未同步，请检查[延后和重试范围](02-ansible.md#保存与部署)。
