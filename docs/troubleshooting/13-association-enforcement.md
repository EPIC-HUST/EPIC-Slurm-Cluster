---
layout: default
title: 账户、分区关联或 QoS 拒绝提交
parent: 故障排查
nav_order: 13
---

<a id="association-enforcement-recovery"></a>
<a id="association-强制导致正常用户无法提交"></a>

# 账户、分区关联或 QoS 拒绝提交

用户提交时收到 `Invalid account or account/partition combination specified`，或报 QoS、提交数量限制时，先保留错误原文。Slurm 用 Association 记录用户、记账账户、集群和分区之间的关联。登录成功并不代表这次提交使用的组合有效。

## 业务管理员核对本次申请

请用户提供分区全名、Account、QoS 和提交时间。用实际用户名替换 `visitor`，在控制节点检查清单与部署计划。

```bash
sudo epic-user show visitor
sudo epic-user plan
```

1. 确认用户有效、未停用，目标计算节点已授予 `slurm`。只有 `ssh` 授权不能提交作业。
2. 对照脚本或 OOD 表单中的分区、记账账户和 QoS，尤其是从别人的脚本复制来的参数。若选错，请用户改用已有授权。
3. 如果刚开通、恢复或续期，确认部署已经成功。涉及延后或重试的变更按[用户检查或部署失败](06-user-onboarding.md)处理。

## 超级管理员核对实际关联

在控制节点先查连接与生效策略，再查询目标用户。下面按仓库的集群名 `epic` 举例。

```bash
sacctmgr ping
scontrol show config | grep AccountingStorageEnforce
sacctmgr -nP show assoc WOPLimits Cluster=epic User=visitor format=User,Account,Partition,QOS,DefaultQOS,MaxSubmitJobs
```

- 连接失败时，先恢复 [SlurmDBD](09-slurmdbd.md)。查询失败时不能认定关联缺失。
- 记录缺失或与已部署清单不符时，核对受影响的用户和分区，检查关联部署及审计结果。若清单未变而数据库已偏离，普通增量计划可能为空，需评估修复范围后再同步。
- 若 `MaxSubmitJobs=0`，检查到期回收和续期部署。集群用该字段阻止到期账户提交。恢复授权的部署完成后才解除限制，请勿直接清除。
- 若仅指定某个 QoS 时失败，核对关联中的 QoS 和默认值，再查相应的限额。

仓库配置为 `AccountingStorageEnforce=limits,qos`。移除这项设置会影响其他用户的授权和限额。请保留全局检查，针对实际缺失的关联或授权处理，避免删除记账库或 Slurm 状态。
{: .pg-warn }

修复后再次核对同一用户的关联，请用户用相同账户和目标分区提交一份短作业。拿到作业号后仍在等待时，继续看[排队原因](01-job-pending.md)。
