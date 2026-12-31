---
layout: default
title: 账户、分区关联或 QoS 拒绝提交
parent: 故障排查
grand_parent: 超级管理员
nav_order: 13
---

<a id="association-enforcement-recovery"></a>
<a id="association-强制导致正常用户无法提交"></a>

# 账户、分区关联或 QoS 拒绝提交

用户提交时收到 `Invalid account or account/partition combination specified`，或报 QoS、提交数量限制时，先保留错误原文。Slurm 用 Association 记录用户、记账账户、集群和分区之间的关联。登录成功并不代表这次提交使用的组合有效。

## 业务管理员核对本次申请

在控制节点执行 `sudo epic-user show visitor`。用目标用户名替换 `visitor`，对照账户、分区和提交权限。授权修改后要[部署](../admin/index.md#deploy)。

## 超级管理员核对实际关联

```bash
sacctmgr -nP show assoc WOPLimits Cluster=epic User=visitor format=User,Account,Partition,QOS,DefaultQOS,MaxSubmitJobs
```

- 记录缺失或与已部署清单不符时，核对受影响的用户和分区，检查关联部署及审计结果。若清单未变而数据库已偏离，普通增量计划可能为空，需评估修复范围后再同步。
- 若 `MaxSubmitJobs=0`，检查到期回收和续期部署。集群用该字段阻止到期账户提交。恢复授权的部署完成后才解除限制，请勿直接清除。
- 若仅指定某个 QoS 时失败，核对关联中的 QoS 和默认值，再查相应的限额。

用原账号和原分区重新提交，应返回作业号。
