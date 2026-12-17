---
layout: default
title: 用户检查或部署失败
parent: 故障排查
nav_order: 6
---

<a id="用户配置工作包失败"></a>

# 用户检查或部署失败

如果在「用户目录」能找到用户，却无法登录或提交作业，先打开 OOD **User Management → 待部署**。清单版本和已部署版本可能不同。只保存过的修改，需要按[网页开通流程](../admin/users.md#网页操作)检查并部署。

## 先确认失败的是哪一步

- **检查失败**。记下版本、目标用户、节点和报错。检查模式不会创建账户或分发密钥。新账户尚不存在时，个别属主警告与明确的预检失败要分开看。
- **部署失败或中断**。某些节点可能已经改过。在「待部署」核对重试范围。网页给出的 `epic-user-web-<任务 ID>.service` 可供超级管理员定位日志。
- **部署成功但仍不可用**。核对是否延后了目标节点。只有 OOD 登录失败时，确认账户有效，且已为新增或恢复的普通用户[设置 OOD 密码](../admin/commands.md#修改-ood-密码)。

业务管理员也可以在控制节点运行下列只读查询，用实际用户名替换 `visitor`。

```bash
sudo epic-user show visitor
sudo epic-user plan
sudo epic-user history --last 10
```

## 从第一个失败任务定位

`user_onboarding.yml` 按本次计划选择任务。通常先处理 Linux 身份和 SSH，再处理 Slurm 关联、配额、OOD 用户目录和菜单。涉及到期回收时，控制节点会先撤销 OOD 密码、限制新提交并取消排队作业。续期后的提交限制在相关授权部署完成后才解除。

| 最先报错的位置 | 下一步 |
| --- | --- |
| `Identity preflight failed` | 请超级管理员[核对 UID/GID 冲突](14-identity-conflict.md)。 |
| `SSH preflight failed` | [检查账户是否存在、数字身份是否一致](15-ssh-preflight.md)。 |
| Slurm 关联或限额 | 查看[账户与分区授权](13-association-enforcement.md)。连接报错转到 [SlurmDBD](09-slurmdbd.md)。 |
| 节点不可达 | 先确认离线范围。若决定延后，按[离线节点的延后与恢复](../admin/users.md#离线节点的延后与恢复)操作。 |
| 配额、OOD 目录或菜单 | 记录失败主机和路径，请超级管理员核对挂载、配额与目录权限。 |

## 修复后重试

在「待部署」重新预览，确认所有管理员的变更、重试、到期回收和延后范围，再由同一人完成检查和部署。用终端时，按[检查和部署](../admin/commands.md#检查和部署)保持各阶段的节点选择一致。

即使把清单改回原样，也要检查是否仍有重试任务。请保留重试文件，避免用完整 `site.yml` 覆盖故障现场。成功后复查 `plan`，并请用户实际验证登录或作业提交。
{: .pg-warn }
