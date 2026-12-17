---
layout: default
title: SlurmDBD 或 MariaDB 无法连接
parent: 故障排查
nav_order: 9
---

# SlurmDBD 或 MariaDB 无法连接

`squeue` 能看到运行中的作业，`sacct` 却返回连接错误时，先保存报错和时间。若仅查不到一份作业，先核对作业号、查询时段和可见范围。没有记录本身不足以判断数据库故障。

## 从控制节点检查记账服务

业务管理员可运行 `sacctmgr ping`。若请求失败，或多个用户持续查不到近期记账记录，请将结果交给超级管理员。记账服务异常期间，不要根据空结果重提作业或删除授权。

超级管理员在运行 SlurmDBD 的主机上检查服务和同一时段的日志。

```bash
systemctl status mariadb slurmdbd munge --no-pager
sudo journalctl -u mariadb -u slurmdbd --since today --no-pager
sudo tail -n 50 /var/log/slurm/slurmdbd.log
sudo stat -c '%U:%G %a %n' /etc/slurm/slurmdbd.conf
```

| 首条相关错误 | 接着查什么 |
| --- | --- |
| 无法连接 SlurmDBD | 核对 `AccountingStorageHost`、主机解析、服务状态和监听端口。用 `sudo ss -lntp` 核对实际监听，SlurmDBD 默认端口为 `6819`。 |
| SlurmDBD 无法连接 MariaDB | 仓库配置使用本机 `localhost`。检查本地数据库服务、连接方式和数据库授权，不能仅凭 TCP `3306` 是否监听判断。 |
| 配置不可读或数据库拒绝认证 | `/etc/slurm/slurmdbd.conf` 应为 `slurm:slurm`、`0600`。在受保护环境中核对 Vault 配置、数据库用户和授权。 |
| MUNGE 或协议错误 | 对照两端时间、MUNGE 状态和 Slurm 组件版本，排除认证和升级不一致。 |

配置文件含数据库口令。不要把文件内容或密钥贴到工单，也不要用清空数据库的方式测试连接。
{: .pg-warn }

修复后重新执行 `sacctmgr ping`，再用一份已知作业核对 `sacct -j 12345 --format=JobID,Account,State,Elapsed`。如连接已恢复但控制器仍报 `Unknown TRES`，继续[检查资源登记](10-unknown-tres.md)。
