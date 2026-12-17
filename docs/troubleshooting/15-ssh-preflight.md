---
layout: default
title: SSH 预检失败
parent: 故障排查
nav_order: 15
---

<a id="ssh-missing-managed-user"></a>
<a id="ssh-预检报受管用户不存在"></a>

# SSH 预检失败

看到 `SSH preflight failed for … on …`，先记下报错中的**用户名和主机名**。这一步检查目标主机上是否有该用户，以及 UID、主 GID 是否匹配。此时还没进入本轮的密钥生成或分发，不必先换密钥。

## 业务管理员核对部署计划

在控制节点用报错中的用户名替换 `visitor`。

```bash
sudo epic-user show visitor
sudo epic-user plan
```

看故障主机是否在 `deferred_hosts`，再核对 `identity`、`ssh` 和 `pending` 中有没有这个用户。

- **身份任务还在延后**。确认节点已上线，在网页取消勾选该节点，预览「恢复同步」，再检查并部署。命令行需在各阶段明确指定 `--resume`，详见[离线节点恢复](../admin/users.md#离线节点的延后与恢复)。
- **已有失败或中断的任务**。核对失败阶段和重试范围，先解决[用户配置部署故障](06-user-onboarding.md)。
- **计划只有 SSH 任务，或计划为空但主机缺少账户**。请超级管理员核实实际身份。普通增量部署只会处理计划选中的任务，重复提交同一计划未必会补建账户。

受管用户需要一致的 Linux 身份。某台计算节点的 `ssh` 授权决定是否给这个用户分发受管公钥。不要为解决身份错误额外开通 SSH 直连。
{: .pg-note }

## 超级管理员核对主机

在报错主机运行 `getent passwd visitor` 和 `id visitor`，将 UID 和主 GID 与出错版本的清单对照。

- 查得到用户但编号不符，先按 [UID/GID 冲突](14-identity-conflict.md)核实文件归属。
- 查不到用户，核对身份任务是否选中该主机和用户。若是在接入新节点，先按[新增节点清单](../developer/07-add-node-checklist.md)完成身份同步，再处理 SSH。
- 身份一致时，复查失败时间、主机名和当时的清单版本，确认预检读取的用户数据库与当前结果一致。

如需单独执行 SSH 剧本，先确认使用的是已部署基线，并在目标范围内同时包含 `controllers` 和目标计算节点。公钥来自控制节点，私钥保留在控制节点。先检查再部署，不要绕过预检。

最后确认 SSH 预检通过，并按原授权验证访问。仅获 Slurm 权限的用户，用作业提交验证即可。
