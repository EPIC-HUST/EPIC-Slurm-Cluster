---
layout: default
title: 故障排查
nav_order: 8
has_children: true
has_toc: false
---

<a id="故障手册"></a>

# 故障排查

<img class="peppa-float" src="{{ '/assets/img/peppa-troubleshooting.png' | relative_url }}" alt="">

作业从队列里消失了，先别急着再提交一次。在 OOD 的 **Jobs** 页面找到作业号，或在[控制节点终端](../user/07-cmd-access.md)查询状态。下面用 `12345` 代表你的作业号。

```bash
squeue -u "$USER"
sacct -j 12345 --format=JobID,State,ExitCode,Elapsed,NodeList
```

还在排队时看 `squeue` 的等待原因。作业离开队列后，看 `sacct` 的状态、退出码和耗时。提交时就报错、没拿到作业号的话，请保留提交入口、分区和原始报错。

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

## 管理员问题

业务管理员可以在 OOD 和控制节点核对用户清单、部署记录与作业状态。需要查看系统日志、修复主机或直接运行 Ansible 时，请联系超级管理员。

- 用户已保存，但登录或提交权限仍未生效，先看[用户检查或部署失败](06-user-onboarding.md)。
- 作业提交被拒，或只有某个分区异常，先看[作业或分区异常](07-job-partition.md)。
- 多个会话打不开同一节点的共享目录，按 [OOD 会话目录不可用](08-ood-session-storage.md)收集证据。

<a id="developer-troubleshooting"></a>

## 开发者与部署问题

| 报错或影响范围 | 排查入口 |
| --- | --- |
| 多个账户查不到记账记录，`sacctmgr ping` 失败 | [SlurmDBD 或 MariaDB 无法连接](09-slurmdbd.md) |
| 控制器报 `Unknown TRES` | [核对资源登记与记账配置](10-unknown-tres.md) |
| 监控目标为 `DOWN`，或图表缺数 | [Prometheus target 或 exporter 下线](11-monitoring-target.md) |
| 计算节点出现 `DOWN`、`DRAIN` 或 `INVALID_REG` | [查看节点状态与恢复条件](12-node-state.md) |
| 有效账户提交时提示 Account、分区关联或 QoS 无效 | [核对 Association 与限额](13-association-enforcement.md) |
| `Identity preflight failed` | [UID/GID 冲突](14-identity-conflict.md) |
| `SSH preflight failed` | [受管账户缺失或数字身份不符](15-ssh-preflight.md) |

## 需要协助时

请把出现问题的时间和时区、入口、节点或分区、作业号、复现步骤，以及第一条相关错误发给管理员。部署故障再附清单版本和失败的任务名。能稳定复现的文档或代码问题可以[提交 Issue](https://github.com/epic-hust/EPIC-Slurm-Cluster/issues/new/choose)。

只附排查所需的几行日志，先去掉个人信息、密码、令牌和带凭据的会话链接。请勿上传私钥、Vault 文件、MUNGE 密钥、数据库或 BMC 凭据。
{: .pg-warn }
