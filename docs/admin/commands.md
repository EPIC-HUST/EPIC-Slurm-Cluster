---
layout: default
title: 用户管理命令对照
parent: 一般管理员
nav_order: 1
---

<a id="管理员可用命令"></a>

<a id="管理员命令参考"></a>

# 用户管理命令对照

在[控制节点终端](../user/07-cmd-access.md)执行。以下命令里的用户名、UID 和节点名均为示例。开户、改权限、续期、停用和恢复后，统一执行[检查和部署](#检查和部署)。

<a id="查询和部署"></a>

## 查询与筛选

```bash
sudo epic-user list
sudo epic-user list --group EPIC-RL
sudo epic-user list --account epic-rl --right slurm --host epic-cluster-compute-rtx4070-01
sudo epic-user list --expiring 30
sudo epic-user list --expired
sudo epic-user show visitor
sudo epic-user history --last 10
```

`show` 输出中的 `status` 是账户状态，`expires_at` 是截止日，`access` 是各节点的授权。

## 新增用户

为访客开通 90 天的 RTX4070-01 作业权限。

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

| 操作 | 命令 |
| --- | --- |
| 停用 | `sudo epic-user disable exampleuser` |
| 恢复 | `sudo epic-user enable exampleuser` |
| 立即回收到期权限并取消排队作业 | `sudo epic-user expire`，直接生效 |

## 检查和部署

查看本次变更，执行检查。

```bash
sudo epic-user plan
sudo epic-user check
```

用 `plan` 输出的 `revision` 部署。示例版本为 12。再次查看计划，本次变更应已清空。

```bash
sudo epic-user apply --revision 12
sudo epic-user plan
```

### 延后离线节点

```bash
sudo epic-user plan  --defer epic-cluster-compute-a100-01
sudo epic-user check --defer epic-cluster-compute-a100-01
sudo epic-user apply --defer epic-cluster-compute-a100-01
sudo epic-user plan
```

节点应列在 `deferred_hosts` 中。

### 恢复节点同步

```bash
sudo epic-user plan  --resume epic-cluster-compute-a100-01
sudo epic-user check --resume epic-cluster-compute-a100-01
sudo epic-user apply --resume epic-cluster-compute-a100-01
sudo epic-user plan
```

`plan` 中的 `deferred_hosts` 和 `pending` 应不再列出该节点。

## 修改 OOD 密码

按提示输入两次新密码。普通用户可立即用新密码登录。

```bash
sudo epic-user ood-passwd exampleuser
```
