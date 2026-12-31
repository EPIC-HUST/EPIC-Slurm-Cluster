---
layout: default
title: SSH 预检失败
parent: 故障排查
grand_parent: 超级管理员
nav_order: 15
---

<a id="ssh-missing-managed-user"></a>
<a id="ssh-预检报受管用户不存在"></a>

# SSH 预检失败

看到 `SSH preflight failed for … on …`，先记下报错中的**用户名和主机名**。这一步检查目标主机上是否有该用户，以及 UID、主 GID 是否匹配。此时还没进入本轮的密钥生成或分发，不必先换密钥。

## 业务管理员核对部署计划

在控制节点执行 `sudo epic-user plan`，查看报错节点对应的任务。

- 延后同步的节点上线后，[恢复同步](../admin/index.md#离线节点的延后与恢复)。
- 上次部署中断时，按[失败任务](../admin/index.md#用户检查或部署失败)处理。

## 超级管理员核对主机

在报错主机运行 `getent passwd visitor`，将 `visitor` 换成目标用户名。

- 查得到用户但编号不符，先按 [UID/GID 冲突](14-identity-conflict.md)核实文件归属。
- 查不到用户，核对身份任务是否选中该主机和用户。若是在接入新节点，先按[新增节点清单](../developer/07-add-node-checklist.md)完成身份同步，再处理 SSH。

重新部署后，SSH 任务应通过，已授权用户可登录目标节点。
