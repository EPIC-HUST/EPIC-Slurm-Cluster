---
layout: default
title: 启用记账后出现 Unknown TRES
parent: 故障排查
grand_parent: 超级管理员
nav_order: 10
---

# 启用记账后出现 Unknown TRES

TRES 是 Slurm 记账的资源类型。按报错中的资源名对照两处记录。

```bash
scontrol show config | grep -E 'ClusterName|AccountingStorage(Type|Host|TRES)|GresTypes'
sacctmgr show tres format=Type%16,Name%40,ID%8
```

`GresTypes` 应包含 `gpu,shard`，`AccountingStorageTRES` 应包含 `gres/gpu,gres/shard`。记账库中应有对应的两条 `gres` 记录。

## 确认恢复

核实缺失项后，由超级管理员修复对应的集群注册、受管配置或组件版本，再按部署流程使配置生效。保留已有资源 ID 和历史记录，避免直接删表或重建记账库。

重查对应资源，确认日志不再出现 `Unknown TRES`。
