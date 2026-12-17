---
layout: default
title: OOD 会话目录不可用
parent: 故障排查
nav_order: 8
---

# OOD 会话目录不可用

如果 OOD 能打开会话卡片，却读不到启动脚本、连接文件或日志，先记下应用、作业号、计算节点、时间和报错路径。只有一个日志文件缺失时，先查[日志实际写到了哪里](17-job-finishes-immediately.md)。

## 先确定是不是共享目录

OOD 用 `/srv/epic/ood` 在控制节点和计算节点间共享会话文件。两端的 `/home` 和本机 `/workspace` 各自独立，规划中的 `/data` 也不承担会话传输。

- **只有一人受影响**。业务管理员核对账户是否成功部署，有无遗留的身份或目录任务。若出现 `Permission denied`，请超级管理员比对两端的 UID、主 GID 和个人目录属主。
- **同一计算节点上多个会话同时报错**。若路径在 `/srv/epic/ood` 下，尤其是出现 I/O 错误或访问超时，请超级管理员检查该节点挂载。
- **目录可读，应用启动报错**。回到[交互应用无法连接](03-interactive-app.md)，从日志区分运行时和代理问题。

## 超级管理员检查挂载

在报错的**计算节点**上检查自动挂载单元，访问共享目录后查看实际文件系统。空闲挂载可以自动卸载，单看挂载点存在或 `.automount` 为 active，不能证明 NFS 当前可读。

```bash
systemctl status srv-epic-ood.automount --no-pager
ls -ld /srv/epic/ood/users
findmnt -T /srv/epic/ood/users
systemctl status srv-epic-ood.mount --no-pager
sudo journalctl -u srv-epic-ood.mount --since today --no-pager
```

`findmnt` 应显示来自 OOD 导出主机的 NFS 文件系统。若目录访问超时，先查看同一时间的挂载日志。回到 **OOD 导出主机**，运行 `sudo exportfs -v`，确认已向故障节点导出 `/srv/epic/ood`，再核对主机名解析和两端连通性。

修复具体的导出、网络或挂载问题前，先评估活跃会话。不要对仍在使用的目录强制卸载，也无需联动重启 Slurm 或 SSH。恢复后在原节点启动一个短会话，确认能连接、读取日志并正常结束。
