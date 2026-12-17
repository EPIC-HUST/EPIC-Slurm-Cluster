---
layout: default
title: Identity 预检报 UID/GID 冲突
parent: 故障排查
nav_order: 14
---

<a id="identity-uid-gid-conflict"></a>

# Identity 预检报 UID/GID 冲突

`Identity preflight failed on …` 表示目标主机的已有用户或组与清单不一致。预检会比较完整的用户和组数据库，冲突对象可能是这次没编辑的用户，也可能是本地未纳管账户。单纯缺少用户通常会进入创建流程。

## 先找出冲突的两端

业务管理员先保留主机名、失败版本和完整冲突行。用实际用户名替换 `visitor`，在控制节点查看清单和计划。

```bash
sudo epic-user show visitor
sudo epic-user plan
```

`epic-user` 部署时使用本次选定的清单版本。`/srv/epic/registry/registry.yml` 保存最新配置，`applied.yml` 是已部署基线。单独执行的基础设施剧本默认通过 `ansible/vars/users.yml` 读取基线。排查旧任务时，先核对版本，避免将后来保存的修改当成失败时的配置。

超级管理员在**报错主机**上同时按名字和编号查询。假设清单要求 `visitor` 的 UID 和私有组 GID 都是 `10901`，请将示例值替换为冲突行中的实际值。

```bash
getent passwd visitor
getent group visitor
getent passwd 10901
getent group 10901
findmnt
```

| 观察结果 | 下一步 |
| --- | --- |
| 同名用户的 UID 或主 GID 不符 | 先核实账号是否属于同一个人，再比对旧、新编号下的文件属主。 |
| 目标编号已经属于其他用户或组 | 停止同步，查清现有身份来源和数据归属。直接复用编号会让文件归属出错。 |
| 组名或组号不一致 | 分清私有组与受管资源组，再核对组清单、成员和文件组权限。 |

## 校准前先保护数据

由超级管理员安排维护，确认相关用户已退出、作业已结束，并检查旧编号下的进程和文件。按挂载点清点每个本地文件系统，包括主目录以外的数据。排除共享 NFS 和嵌套挂载，记录原属主及权限，确认备份和恢复办法后再做针对性的身份迁移。

不要为了迁就一台新机器修改已有用户的集群 UID，也不要对整个主目录递归执行 `chown`。目录内可能有他人的文件、共享组文件或挂载点。
{: .pg-warn }

修复后在目标主机重复 `getent` 查询，确认名称、UID、主 GID 和私有组一致。再到控制节点核对[重试范围并重新检查部署](06-user-onboarding.md)。恢复调度前确认原用户能访问自己的文件，同时保留原有组权限。
