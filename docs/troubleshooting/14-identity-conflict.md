---
layout: default
title: Identity 预检报 UID/GID 冲突
parent: 故障排查
grand_parent: 超级管理员
nav_order: 14
---

<a id="identity-uid-gid-conflict"></a>

# Identity 预检报 UID/GID 冲突

`Identity preflight failed on …` 表示目标主机的已有用户或组与清单不一致。预检会比较完整的用户和组数据库，冲突对象可能是这次没编辑的用户，也可能是本地未纳管账户。单纯缺少用户通常会进入创建流程。

## 先找出冲突的两端

在控制节点用 `sudo epic-user show visitor` 取得用户编号。在冲突主机上按报错中的用户名和编号查找对应记录。

```bash
getent passwd visitor
getent group visitor
getent passwd 10901
getent group 10901
```

| 观察结果 | 下一步 |
| --- | --- |
| 同名用户的 UID 或主 GID 不符 | 先核实账号是否属于同一个人，再比对旧、新编号下的文件属主。 |
| 目标编号已经属于其他用户或组 | 停止同步，查清现有身份来源和数据归属。直接复用编号会让文件归属出错。 |
| 组名或组号不一致 | 分清私有组与受管资源组，再核对组清单、成员和文件组权限。 |

## 校准前先保护数据

由超级管理员安排维护，确认相关用户已退出、作业已结束，并检查旧编号下的进程和文件。按挂载点清点每个本地文件系统，包括主目录以外的数据。排除共享 NFS 和嵌套挂载，记录原属主及权限，确认备份和恢复办法后再做针对性的身份迁移。

修复后重新[检查和部署](../admin/index.md#deploy)，身份任务应通过。
