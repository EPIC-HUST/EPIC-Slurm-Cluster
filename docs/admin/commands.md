---
layout: default
title: 管理员命令参考
parent: 管理员指南
nav_order: 3
---

<a id="管理员可用命令"></a>

# 管理员命令参考

打开 [OOD 控制节点终端](../user/07-cmd-access.md)，先用 `epic-user --help` 或 `epic-user edit --help` 查参数。网页和命令行操作的是同一份清单。已经在网页保存的变更可以直接从计划开始检查。

| 我要做什么 | 入口 |
| --- | --- |
| 核对用户名、权限和操作记录 | [查询与筛选](#查询与筛选) |
| 开户，给用户分配一个或多个组 | [新增用户](#新增用户) |
| 给已有用户添加 SSH 或 Slurm 权限 | [调整授权](#调整授权) |
| 续期、停用或恢复 | [账户状态](#续期停用与恢复) |
| 部署、延后离线节点或恢复同步 | [检查和部署](#检查和部署) |
| 给已部署的普通用户设置门户密码 | [修改 OOD 密码](#修改-ood-密码) |

<a id="查询和部署"></a>

网页「待部署」里的「查看终端命令」会根据当前版本和节点选择生成命令，复制后请先核对。下面的用户名、UID、版本号和节点名均为示例。

## 查询与筛选

终端中的 `list` 和 `show` 同样显示已保存的清单，实际部署范围用 `plan` 核对。

```bash
sudo epic-user list
sudo epic-user list --group EPIC-RL
sudo epic-user list --account epic-rl --right slurm --host epic-cluster-compute-rtx4070-01
sudo epic-user list --expiring 30
sudo epic-user list --expired
sudo epic-user show visitor
sudo epic-user history --last 10
```

两类管理员查看帮助、只读浏览清单、快照和日志均无需 sudo。新加入管理员组后请重新登录。最新清单保存在 `registry.yml`，最近一次成功部署的基线保存在 `applied.yml`，首次部署前可能还没有基线。修改请通过网页或 `sudo epic-user`，以保留校验和操作记录。

```bash
epic-user --help
epic-user add --help
ls -l /srv/epic/registry/snapshots/
less /srv/epic/registry/registry.yml
less /srv/epic/registry/applied.yml
tail -n 10 /srv/epic/registry/history.jsonl
```

## 新增用户

下面的命令对应[访客开通示例](users.md#网页操作)。如果已在网页保存，请跳过这条命令。

```bash
sudo epic-user add visitor --uid 10901 --account epic-rl --groups EPIC-RL \
  --access epic-cluster-compute-rtx4070-01=slurm --valid-days 90
```

给另一名用户配置两个组，并为两台计算节点分别授权时，可以这样写。

```bash
sudo epic-user add exampleuser --uid 10099 --account epic-rl \
  --groups EPIC-RL,CGCL \
  --access epic-cluster-compute-a100-01=ssh,slurm \
  --access epic-cluster-compute-rtx4070-01=slurm
```

`add` 的有效期参数可选 `--expires YYYY-MM-DD`、`--valid-days N` 或 `--permanent`，省略时永久有效。新增和下方的编辑操作都只保存清单，之后请[检查和部署](#检查和部署)。

## 调整授权

每个 `--access` 会**替换这台主机的完整授权**，可填 `ssh`、`slurm`、`ssh,slurm` 或 `none`。未指定的主机保持原样。例如，给已有 Slurm 权限的用户增加 SSH 直连时，要把两项一起写上。`--groups` 也会替换全部受管附加组，传入空字符串可清空。

| 想做的调整 | 命令 |
| --- | --- |
| 给 RTX 4070 增加 SSH 直连，保留 Slurm 提交 | `sudo epic-user edit exampleuser --access epic-cluster-compute-rtx4070-01=ssh,slurm` |
| 撤销这台 A100 的全部授权 | `sudo epic-user edit exampleuser --access epic-cluster-compute-a100-01=none` |
| 只保留 CGCL 组，改用 cgcl 记账 | `sudo epic-user edit exampleuser --groups CGCL --account cgcl` |

## 续期、停用与恢复

续期方式任选一种。注意按天续期用 `--days`，新增时才用 `--valid-days`。

| 有效期 | 命令 |
| --- | --- |
| 最后可用日为 2028 年 6 月 30 日 | `sudo epic-user renew visitor --expires 2028-07-01` |
| 延长 90 天 | `sudo epic-user renew visitor --days 90` |
| 永久有效 | `sudo epic-user renew visitor --permanent` |

执行 `sudo epic-user disable exampleuser` 可人工停用账户，执行 `sudo epic-user enable exampleuser` 可恢复账户。两者都需要部署。

如需手动处理已部署清单中的到期账户，先运行 `sudo epic-user expire --check` 预览。核对名单后，`sudo epic-user expire` 会**立即回收**访问权限并取消排队作业，无需再执行 `apply`。

## 检查和部署

`validate` 校验清单，`plan` 显示差异和执行范围，两者都不连接计算节点。`check` 检查节点和 SlurmDBD 的实际状态。`apply` 才执行部署。

```bash
sudo epic-user validate
sudo epic-user plan
sudo epic-user check
```

核对计划和检查结果后，执行 `sudo epic-user apply`。多人协作时建议指定刚审阅的版本，例如 `sudo epic-user apply --revision 12`。若清单已变化，命令会中止，请重新预览和检查。

若要延后某台计算节点，请在三个阶段使用相同的 `--defer` 参数。

```bash
sudo epic-user plan  --defer epic-cluster-compute-a100-01
sudo epic-user check --defer epic-cluster-compute-a100-01
sudo epic-user apply --defer epic-cluster-compute-a100-01
```

节点恢复后，将三个阶段的参数改为 `--resume`。可以重复指定 `--defer` 或 `--resume` 处理多台节点。即使用 `--full` 全量部署，也要显式恢复已延后的节点。

```bash
sudo epic-user plan  --resume epic-cluster-compute-a100-01
sudo epic-user check --resume epic-cluster-compute-a100-01
sudo epic-user apply --resume epic-cluster-compute-a100-01
sudo epic-user plan
```

最后一次 `plan` 用来确认积压任务已补齐。新增和恢复用户还需[设置 OOD 密码并核对访问权限](users.md#4-设置密码并确认能用)。

## 修改 OOD 密码

在交互式终端中运行以下命令，按提示输入新密码并确认。不要将密码写进命令、工单或用户清单。

```bash
sudo epic-user ood-passwd exampleuser
```

目标必须是已部署且有效的普通账户。命令会核对控制节点的 UID、GID、登录 shell 和管理员组。管理员、未部署、停用、过期或相关部署中断的账户不能通过此命令重置密码。恢复用户后需先成功部署，再设置密码。管理员自身的密码问题由超级管理员处理。

密码写入 OOD 认证文件。操作日志记录操作者、目标用户、时间和操作结果，不保存口令或哈希。

## 旧命令迁移

超级管理员部署新版 `administrators.yml` 后，`epic-operators` 的 sudo 入口只剩 `/usr/local/sbin/epic-user`。过去使用的 `sudo git`、`sudo env … ansible-playbook` 和直接 `sudo htpasswd` 授权同时撤销。若仍能使用旧命令，请联系超级管理员检查 `sudo -l` 及其他组授权。
