---
layout: default
title: SlurmDBD 或 MariaDB 无法连接
parent: 故障排查
grand_parent: 超级管理员
nav_order: 9
---

# SlurmDBD 或 MariaDB 无法连接

在控制节点执行 `sacctmgr ping`。记账服务无法响应时，按 SlurmDBD 日志里的报错处理。

```bash
sudo journalctl -u mariadb -u slurmdbd --since today --no-pager
```

| 首条相关错误 | 接着查什么 |
| --- | --- |
| 无法连接 SlurmDBD | 核对 `AccountingStorageHost`、主机解析、服务状态和监听端口。用 `sudo ss -lntp` 核对实际监听，SlurmDBD 默认端口为 `6819`。 |
| SlurmDBD 无法连接 MariaDB | 仓库配置使用本机 `localhost`。检查本地数据库服务、连接方式和数据库授权，不能仅凭 TCP `3306` 是否监听判断。 |
| 配置不可读或数据库拒绝认证 | `/etc/slurm/slurmdbd.conf` 应为 `slurm:slurm`、`0600`。在受保护环境中核对 Vault 配置、数据库用户和授权。 |
| MUNGE 或协议错误 | 对照两端时间、MUNGE 状态和 Slurm 组件版本，排除认证和升级不一致。 |

恢复后，`sacctmgr ping` 应返回 `UP`，`sacct` 能查询作业记录。
