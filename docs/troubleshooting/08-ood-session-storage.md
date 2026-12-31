---
layout: default
title: OOD 会话目录不可用
parent: 故障排查
grand_parent: 超级管理员
nav_order: 8
---

# OOD 会话目录不可用

OOD 将会话文件放在 `/srv/epic/ood`，计算节点通过 NFS 按需挂载。

## 先确定是不是共享目录

- **只有一人受影响**。业务管理员核对账户是否成功部署，有无遗留的身份或目录任务。若出现 `Permission denied`，请超级管理员比对两端的 UID、主 GID 和个人目录属主。
- **同一计算节点上多个会话同时报错**。若路径在 `/srv/epic/ood` 下，尤其是出现 I/O 错误或访问超时，请超级管理员检查该节点挂载。
- **目录可读，应用启动报错**。回到[交互应用无法连接](03-interactive-app.md)，从日志区分运行时和代理问题。

## 超级管理员检查挂载

按[共享目录](../developer/10-shared-storage.md#ood)查看出错主机的挂载来源。若挂载失败，在计算节点执行以下命令查看错误。

```bash
sudo journalctl -u srv-epic-ood.mount --since today --no-pager
```

修复后，用原账户打开同一节点上的会话目录，应能读取启动日志。
