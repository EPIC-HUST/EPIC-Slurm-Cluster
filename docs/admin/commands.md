---
layout: default
title: 管理员可用命令
parent: 管理员文档
nav_order: 3
---

# 管理员可用命令

业务管理员可使用 [OOD 用户管理页面](users.md#网页操作)维护清单、检查和部署增量变更，或登录控制节点执行 `sudo epic-user`。日常 Slurm 作业管理权限保持不变。遇到仓库更新、基础设施变更或需要直接运行 Ansible 的故障，请联系超级管理员。

## 查询和部署

用 `epic-user --help` 查看全部命令，用 `epic-user edit --help` 查看单个命令的参数、权限、示例和生效时机。两类管理员均可[直接只读浏览清单和历史](users.md#查询与筛选)。

```bash
sudo epic-user list
sudo epic-user show exampleuser
sudo epic-user validate
sudo epic-user plan
sudo epic-user check
sudo epic-user apply
```

部署会处理所有待发布的用户变更。多人协作时，核对 `plan` 中的修改和版本号，再用 `sudo epic-user apply --revision 12` 指定审阅过的版本。新增、续期、停用及离线主机处理见[用户管理](users.md)。

## 修改 OOD 密码

在交互式终端中运行以下命令，按提示输入新密码并确认。不要将密码写进命令、工单或用户清单。

```bash
sudo epic-user ood-passwd exampleuser
```

目标必须是已部署且有效的普通账户。命令会核对控制节点的 UID、GID、登录 shell 和管理员组。管理员、未部署、停用、过期或相关部署中断的账户不能通过此命令重置密码。恢复用户后需先成功部署，再设置密码。管理员自身的密码问题由超级管理员处理。

密码写入 OOD 认证文件。操作日志记录操作者、目标用户、时间和操作结果，不保存口令或哈希。

## 旧命令迁移

超级管理员部署新版 `administrators.yml` 后，`epic-operators` 的 sudo 入口只剩 `/usr/local/sbin/epic-user`。原先的 `sudo git`、`sudo env … ansible-playbook` 和直接 `sudo htpasswd` 授权同时撤销。若仍能使用旧命令，请联系超级管理员检查 `sudo -l` 及其他组授权。
