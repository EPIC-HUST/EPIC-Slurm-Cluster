---
layout: default
title: 系统运维
nav_order: 6
has_children: true
has_toc: false
---

# 系统运维

从空机接手部署时，先看[部署指南](../other/03-development-records.md)。下列检查适用于已经建好的集群。

如果只需给同学开通账号或调整作业，请先看[管理员指南](../admin/index.md)。这里的步骤供维护控制节点、计算节点和部署仓库的超级管理员使用。

## 今天要做什么？

| 任务 | 从哪里开始 |
| --- | --- |
| 接手一台机器、准备升级或重启 | 先看[各节点维护状态](12-node-maintenance.md)，确认这台机器的软件来源、手工配置和待验证事项。 |
| 排查服务异常、检查空间，或安排停机 | [服务巡检与节点维护](05-operations.md)列出每条命令在哪台机器执行，以及何时可以恢复接单。 |
| 升级站点、任免管理员或发布 OOD 首页 | [超级管理员操作](06-superadmin.md)说明剧本顺序、权限和凭据。 |
| 节点换址、主机名指向回环或旧地址 | 按[内网主机名维护](11-network-address-plan.md#cluster-hosts)先更新控制节点，再同步计算节点，逐机验证解析。 |
| 把旧用户清单迁入控制节点 | 按[用户清单迁移](registry.md)判断现有格式。已有清单时不要重复初始化。 |
| 接入一台计算节点 | 从[新增节点清单](07-add-node-checklist.md)开始，按[地址规划](11-network-address-plan.md)核对租约，再[准备运行环境](08-compute-node-environment.md)。 |
| 维护 A100 的本地盘、GPU 隔离或 Docker | 用 [A100 节点基线](09-a100-node-baseline.md)核对现场。 |
| 区分网页会话目录和计划中的数据盘 | 查[共享存储](10-shared-storage.md)。当前 OOD 依赖自己的 NFS 导出。 |

**先确定受影响的范围。** 一个人、一个分区和整个集群的故障，排查起点不同。请留下时间、主机、用户和作业号，按[故障排查](../troubleshooting/index.md)收集证据，再决定是否需要变更。
{: .pg-tip }
