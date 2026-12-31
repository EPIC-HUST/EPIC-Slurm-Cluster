---
layout: default
title: 备份与恢复
parent: 超级管理员
nav_order: 6
---

# 备份与恢复

## 1. 根据本次改动选要保留的东西

| 要改什么 | 要找回的内容 | 恢复后用什么验证 |
| --- | --- | --- |
| 应用、服务配置 | 上一次可用的 Git 提交、本站单独修改的文件和改动前的实际配置 | 对比部署差异，从网页重新打开应用 |
| 用户清单或权限 | 控制节点整个 `/srv/epic/registry/`，包括历史、已部署版本、待补和中断记录，保留属主与访问控制列表（ACL） | 同一用户的 UID、授权、延后节点和待办与备份时一致 |
| 门户与管理入口 | 门户认证文件 `/etc/ood/auth/htpasswd`、TLS 证书与私钥、SSH 主机身份及需要保留的本机授权 | 本人能从新会话登录，未授权用户仍无法访问 |
| Slurm 调度和记账 | `/etc/slurm/`、调度状态目录、MariaDB 中的记账库、相应数据库授权和凭据、MUNGE 身份认证密钥 | 已知历史作业可查，当前作业状态可解释，普通账号能按权限提交 |
| 重装机器、换盘 | [节点维护页](12-node-maintenance.md)列出的网络、驱动、本机服务、磁盘布局和设备限制，另核对各盘用户文件与网页共享目录 | 主机身份和挂载源正确，抽查用户文件，核对显卡与权限 |

在控制节点用 `scontrol show config` 查 `StateSaveLocation`。仓库声明的是 `/var/lib/slurm/slurmctld`。这是调度器保存当前状态的位置。数据库记录作业历史，两份数据分别保留。涉及升级或整机迁移时，按[Slurm 的备份说明](https://slurm.schedmd.com/upgrades.html)安排服务停写顺序，不能把正在变化的状态目录随手复制一份就当成可恢复的整站备份。

凭据和用户资料存入独立的加密备份介质。解锁方式另行保管。不要把密钥内容、数据库导出或带密码的差异提交进 Git、贴到工单或发到群里。

## 2. 做一次用户清单和记账库备份

在控制节点用 `sudo -i` 打开 root 终端。下例将清单和记账库备份到已挂载的加密介质 `/mnt/epic-backup`。将 `slurm_acct_db` 换成本站数据库名。

```bash
(
  set -euo pipefail
  umask 077
  dest=/mnt/epic-backup
  db=slurm_acct_db
  out=$(mktemp -d "$dest/epic-$(date +%Y%m%d-%H%M%S)-XXXXXX")
  cd "$out"
  tar --acls --xattrs --numeric-owner -C /srv/epic -cpf registry.tar registry
  mariadb-dump --single-transaction --quick --skip-lock-tables --databases "$db" > accounting.sql
  sha256sum registry.tar accounting.sql > SHA256SUMS
  sha256sum -c SHA256SUMS
  printf '已核查备份目录 %s\n' "$out"
)
```

两个文件都应显示 `OK`，最后一行给出备份目录。

## 3. 在隔离环境恢复备份

在隔离机的 root 终端进入备份目录。以下命令将清单还原到新目录，数据库导入空的本地 MariaDB 实例。

```bash
restore=$(mktemp -d)
tar --acls --xattrs --numeric-owner -C "$restore" -xpf registry.tar
ls "$restore/registry"
mariadb --no-defaults --protocol=socket < accounting.sql
mariadb --no-defaults --protocol=socket -e 'SHOW TABLES FROM slurm_acct_db'
```

还原目录应包含 `registry.yml` 和 `applied.yml`，数据库应列出原有记账表。

## 4. 恢复入口

[还原应用版本](../other/01-lab-deployment.md#rollback) · [恢复中断的用户部署](../admin/index.md#部署失败或中断)
