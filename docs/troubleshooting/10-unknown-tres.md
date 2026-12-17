---
layout: default
title: 启用记账后出现 Unknown TRES
parent: 故障排查
nav_order: 10
---

# 启用记账后出现 Unknown TRES

先记下哪个进程报错、报错时间和未知资源的完整名称。TRES 是 Slurm 用来记录 CPU、GPU 等资源的条目。看到 `Unknown TRES` 时，超级管理员需要把控制器配置与记账数据库的条目对照起来。

## 对照控制器与数据库

在控制节点运行以下只读检查。若 `sacctmgr ping` 失败，先恢复 [SlurmDBD 连接](09-slurmdbd.md)，暂缓判断条目是否缺失。

```bash
sacctmgr ping
scontrol show config | grep -E 'ClusterName|AccountingStorage(Type|Host|TRES)|GresTypes'
sacctmgr show cluster
sacctmgr show tres format=Type%16,Name%40,ID%8
```

- 仓库的集群名为 `epic`。若查不到这个集群，请核实控制器连接的记账主机、集群注册状态和初始化记录。
- 当前配置同时声明 `GresTypes=gpu,shard` 和 `AccountingStorageTRES=gres/gpu,gres/shard`。在 TRES 表里找类型为 `gres`、名称为 `gpu` 和 `shard` 的两项，重点核对报错点名的那一项。
- 若配置和登记一致，对照控制器的 `slurmctld -V`、记账主机的 `slurmdbd -V` 及两端日志，确认是否有未完成的升级或旧资源名残留。

## 确认恢复

核实缺失项后，由超级管理员修复对应的集群注册、受管配置或组件版本，再按部署流程使配置生效。保留已有资源 ID 和历史记录，避免直接删表或重建记账库。

重查配置与 TRES 表，确认新日志没有同类错误。用一份申请了对应资源的[短作业](../user/04-shared-resources.md#在-slurm-脚本中申请)验证 `sacct` 的 `AllocTRES`。
