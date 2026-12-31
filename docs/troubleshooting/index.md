---
layout: default
title: 故障排查
parent: 超级管理员
nav_order: 12
has_children: true
has_toc: false
---

<a id="故障手册"></a>

# 故障排查

<img class="peppa-float" src="{{ '/assets/img/peppa-troubleshooting.png' | relative_url }}" alt="">

<a id="user-troubleshooting"></a>

## 用户问题

| 你看到的现象 | 从这里查 |
| --- | --- |
| `PENDING` 或 `PD`，迟迟没开始 | [作业一直排队](01-job-pending.md) |
| `FAILED`、`TIMEOUT`，或者程序报错退出 | [作业立即失败](02-job-failed.md) |
| `COMPLETED`，几秒就结束，却没有预期结果 | [作业瞬间完成](17-job-finishes-immediately.md) |
| Jupyter、Code Server 等应用没有连接按钮，或点了进不去 | [交互应用无法连接](03-interactive-app.md) |
| 程序找不到 GPU，或者只申请了一份却看到整张卡 | [GPU 不可见或数量不对](04-gpu-visibility.md) |
| 写文件、装包或保存模型时提示空间不足 | [磁盘空间不足](05-disk-space.md) |
| 分区名后有 `+`，资源数值像是少了几位 | [Slurm 命令输出截断](16-slurm-output-format.md) |

<a id="admin-troubleshooting"></a>

<a id="管理员问题"></a>

## 一般管理员先查账号与权限

- [开户、授权或部署失败](../admin/index.md#用户检查或部署失败)
- [提交被拒或作业状态异常](../admin/jobs.md)
- [共享会话目录打不开](08-ood-session-storage.md)

<a id="developer-troubleshooting"></a>

<a id="开发者与部署问题"></a>

## 超级管理员排查节点与服务

| 报错或影响范围 | 排查入口 |
| --- | --- |
| 多个账户查不到记账记录，`sacctmgr ping` 失败 | [SlurmDBD 或 MariaDB 无法连接](09-slurmdbd.md) |
| 控制器报 `Unknown TRES` | [核对资源登记与记账配置](10-unknown-tres.md) |
| 监控目标为 `DOWN`，或图表缺数 | [Prometheus target 或 exporter 下线](11-monitoring-target.md) |
| 计算节点出现 `DOWN`、`DRAIN` 或 `INVALID_REG` | [查看节点状态与恢复条件](12-node-state.md) |
| `/dev/ipmi0` 存在，`sudo ipmitool` 仍提示找不到设备 | [检查 SSH 会话的 IPMI 访问权限](../developer/05-operations.md#ipmi-local) |
| 3090 开机慢、网卡只协商到千兆、日志时间差 8 小时或配额服务报错 | [3090 网络、时区与配额排查](18-3090-network-quota.md) |
| 有效账户提交时提示 Account、分区关联或 QoS 无效 | [核对 Association 与限额](13-association-enforcement.md) |
| `Identity preflight failed` | [UID/GID 冲突](14-identity-conflict.md) |
| `SSH preflight failed` | [受管账户缺失或数字身份不符](15-ssh-preflight.md) |
