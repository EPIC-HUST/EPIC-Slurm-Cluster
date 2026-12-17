---
layout: default
title: 用户管理
parent: 管理员文档
nav_order: 1
---

# 用户管理

从 OOD 首页的「Pinned Apps」点击「User Management」，也可以从 Clusters 菜单进入，或直接打开 `/pun/sys/epic_users/`。页面使用当前 OOD 身份，与 OOD Shell 中的 `sudo epic-user` 共用清单和操作记录。

用户目录、详情及待部署变更会标明「普通用户」「业务管理员」或「超级管理员」。在「全部身份」中选择一类即可筛选。身份以 `ansible/vars/administrators.yml` 中的配置为准。

| 操作 | 业务管理员 | 超级管理员 |
| --- | --- | --- |
| 维护普通用户 | 可修改 | 可修改 |
| 调整两类管理员的用户组、Slurm 记账账户、节点 SSH 和 Slurm 授权 | 只读 | 可修改，含本人 |
| 停用管理员或设置管理员有效期 | 不可操作 | 先通过配置撤销管理员身份并部署 |
| 任免管理员 | 不可操作 | 通过[管理员配置和剧本](../developer/06-superadmin.md#管理员权限收敛)办理 |

要调整管理员的资源，超级管理员点击目标用户，在「编辑资源权限」中修改并保存。用户组只包含受管资源组。变更不会修改 sudo 权限或 Slurm 管理级别。

## 网页操作

1. 在「用户目录」中按用户名或 UID 搜索，按用户组、记账账户、节点和权限组合筛选。「即将到期」表示未来 30 天内到期。列表显示已保存的配置，停用和到期账户的原授权可在详情查看。
2. 点击「新增用户」分配 UID、选择用户组和记账账户，逐台勾选 SSH、Slurm。也可以点击已有用户修改授权、调整有效期、停用或恢复。**保存只会更新清单**。如遇版本冲突，请刷新并核对其他管理员的修改。
3. 打开「待部署」，核对所有人的变更，勾选需要延后的离线计算节点。已延后的节点默认勾选，取消勾选表示本次恢复同步。点「预览计划」，核对恢复节点和账户、SSH、公钥读取、OOD 远程文件、配额、Slurm 及到期回收的范围。
4. 点「检查」，等待后台检查成功。确认执行范围后点击「部署变更」并再次确认。检查与部署必须由同一人完成。版本、延后节点或重试范围变化后，请重新预览并检查。网页只处理增量任务。
5. 关闭浏览器不会取消已启动的后台任务。重新打开「待部署」查看最近任务的结果。若检查已通过，重新选择同一批延后节点并预览即可继续。部署失败或中断可能已有部分修改生效，请检查重试范围。新增或恢复用户还需在终端[设置 OOD 密码](commands.md#修改-ood-密码)。
6. 「操作历史」按北京时间显示最近 100 条记录，展开可查看具体修改。页面不提供删除账户、修改 UID、重置密码或运行任意命令的入口。

## 查询与筛选

命令帮助和文件浏览无需 sudo。业务管理员与超级管理员均可直接读取清单、快照和操作日志。新加入管理员组后请重新登录，让组权限生效。

```bash
epic-user --help
epic-user add --help
ls -l /srv/epic/registry/snapshots/
less /srv/epic/registry/registry.yml
less /srv/epic/registry/applied.yml
tail -n 10 /srv/epic/registry/history.jsonl
```

`registry.yml` 是已保存的最新清单，`applied.yml` 是最近一次部署成功的基线。首次部署前可能还没有基线。请通过 `sudo epic-user` 修改清单，以保留校验和操作记录。

```bash
sudo epic-user list
sudo epic-user list --group EPIC-RL
sudo epic-user list --account epic-rl --right slurm --host epic-cluster-compute-rtx4070-01
sudo epic-user show exampleuser
sudo epic-user history --last 10
```

查询显示清单中的期望配置。用 `plan` 查看待部署范围，用 `check` 检查节点和 SlurmDBD。历史记录包含操作人、时间和修改前后的配置。

## 新增用户

先按[用户与组 ID 说明](../id_table_example.md)选择未使用的 UID。以下示例为用户分配两个 Linux 组和一个 Slurm 记账账户。

```bash
sudo epic-user add exampleuser --uid 10099 --account epic-rl \
  --groups EPIC-RL,CGCL \
  --access epic-cluster-compute-a100-01=ssh,slurm \
  --access epic-cluster-compute-rtx4070-01=slurm
```

私有 GID 与 UID 一致。用户目录为 `/home/<用户名>`，默认 shell 为 `/bin/bash`。活动用户默认获得控制节点受管 SSH 公钥。计算节点逐台授权，未列出的节点默认无权限。Slurm Account 用于资源记账和限额，加入组织不会自动授予任何分区。

## 有效期与续期

`add` 可以选用 `--expires YYYY-MM-DD`、`--valid-days N` 或 `--permanent`。不传时默认长期有效。旧清单迁移不推测创建日期，也不自动设置截止日。

```bash
sudo epic-user add visitor --uid 10901 --account epic-rl --groups EPIC-RL \
  --access epic-cluster-compute-rtx4070-01=slurm --valid-days 90
sudo epic-user list --expiring 30
sudo epic-user list --expired
sudo epic-user show visitor
```

日期按北京时间计算，截止日是**不再有效的第一天**。例如 `--expires 2028-07-01` 表示最后可用日为 2028 年 6 月 30 日。剩余 30 天内显示 `expiring`，到期后显示 `expired`。下列续期方式任选其一。

```bash
sudo epic-user renew visitor --expires 2028-07-01
sudo epic-user renew visitor --days 90
sudo epic-user renew visitor --permanent
```

按天续期从当前截止日和今天中较晚的一天起算。已停用用户可续期，仍需单独执行 `enable` 才能恢复。仅执行 `enable` 不能延长已过期的有效期。管理员名单中的用户须保持永久有效。

**开通和续期需要执行下方的检查与部署。** 未部署的续期不会阻止旧日期生效。定时器在北京时间 00:05 检查已部署的清单。可以用 `sudo epic-user expire --check` 预览本次到期回收，使用 `sudo epic-user expire` 立即处理。到期会移除 OOD 密码、禁止新提交、取消仍在排队的作业，保留正在运行的作业和用户文件。现有登录会话不会被强制终止。恢复已过期账户后需重新设置 OOD 密码，已取消的作业不会自动恢复。

## 修改权限

每个 `--access` 替换一台主机的完整授权。可以填写 `ssh`、`slurm`、`ssh,slurm` 或 `none`。未指定的主机保持原样。`--groups` 替换全部受管附加组，空字符串表示清空。

```bash
sudo epic-user edit exampleuser --access epic-cluster-compute-rtx4070-01=ssh,slurm
sudo epic-user edit exampleuser --access epic-cluster-compute-a100-01=none
sudo epic-user edit exampleuser --groups CGCL --account cgcl
```

SSH 变更更新受管公钥、控制节点 SSH 配置和 OOD Remote Files。用户自行添加的公钥不会被删除。Slurm 变更更新 SlurmDBD 和 OOD 分区菜单。正在使用的关联会阻止移除，先检查运行和排队作业。

## 检查和部署

```bash
sudo epic-user validate
sudo epic-user plan
sudo epic-user check
sudo epic-user apply
```

一次部署处理所有已保存的变更。多人操作时可以将 `plan` 返回的版本号传给 `sudo epic-user apply --revision 12`（示例版本为 12）。如果期间有人修改清单，部署会中止。检查模式不会创建账户或分发密钥，新用户尚不存在时可能出现属主检查警告。正式执行后核对用户登录和作业提交，新增用户还需[交互设置 OOD 密码](commands.md#修改-ood-密码)。

计算节点离线时，在 `plan`、`check` 和 `apply` 使用同样的 `--defer` 参数。

```bash
sudo epic-user plan  --defer epic-cluster-compute-a100-01
sudo epic-user check --defer epic-cluster-compute-a100-01
sudo epic-user apply --defer epic-cluster-compute-a100-01
```

部署后，`deferred_hosts` 中的节点持续延后，积压任务保存在 `pending`。即使没有任务，`apply --defer` 也会记住选择。后续普通部署、`--full` 和定时到期回收都会跳过这些节点的本地操作。控制节点的 SSH、OOD 和 Slurm 授权仍会按变更更新。延后不会自动将节点设为 Slurm 的 DRAIN 状态。

节点恢复后，在网页取消勾选该节点并预览、检查、部署，或者依次执行以下命令。可重复指定 `--resume` 恢复多台节点。

```bash
sudo epic-user plan  --resume epic-cluster-compute-a100-01
sudo epic-user check --resume epic-cluster-compute-a100-01
sudo epic-user apply --resume epic-cluster-compute-a100-01
```

成功后再次运行 `sudo epic-user plan`，确认该节点已从延后列表移除并补齐身份、SSH 和配额，再恢复调度。恢复失败时保留延后状态，重试仍需明确指定恢复节点。

## 停用和恢复

```bash
sudo epic-user disable exampleuser
sudo epic-user check
sudo epic-user apply
```

停用保留 UID、数据和原授权记录。部署会设置账户过期和禁止登录的 shell，撤销受管组、集群公钥及分区授权，移除 OOD 密码条目。已有会话和作业需另行处理。任何失败或延后的任务都要复查，不能据此认定全部权限已收回。

恢复使用 `sudo epic-user enable exampleuser`，检查并部署后重新设置 OOD 密码。工具不删除主目录，不提供改名和修改既有 UID 的命令。
