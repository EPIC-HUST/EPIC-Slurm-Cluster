---
layout: default
title: Ansible 架构
parent: 开发者指南
nav_order: 2
---

# Ansible 架构

给一个人增加提交权限，和给集群增加一台计算节点，都会影响 OOD 的主机菜单。前者通过 `epic-user` 向 Ansible 传递指定版本的清单，后者由超级管理员发布主机和分区配置。排查「我已经改了，为什么没生效」时，先看执行的是哪条路径。

## 数据流

| 入口 | 数据从哪里来 | 执行范围 |
| --- | --- | --- |
| 网页「保存到清单」或 `epic-user edit` | 控制节点 `registry.yml` | 校验并保存变更，尚未操作集群 |
| 网页「部署变更」或 `epic-user apply` | 选定版本的完整清单和按节点计算的计划 | `playbooks/user_onboarding.yml` 处理相关用户任务 |
| `epic-user expire` | 已部署的 `applied.yml` 和到期记录 | 处理到期及其重试，跳过未部署的编辑 |
| [管理员权限初始化](../other/bootstrap-ansible.md#node-ssh) | 控制节点现有的 administrator 公钥和计算节点本地授权 | 单独运行 `playbooks/bootstrap.yml`，逐台配置 SSH 和免密 sudo，保留 RDM 与工作站公钥 |
| 独立基础设施剧本 | 仓库的 inventory、变量及角色，涉及用户时默认读 `applied.yml` | 由各 play 的主机范围决定，不能依赖用户工具的延后选项 |

在 `ansible/` 下，`filter_plugins/` 负责计算，角色中的任务读取现状、做预检并执行变更，Jinja 模板生成服务配置。以分区授权为例，`vars/slurm_partitions.yml` 给出主机和分区的对应关系，用户的 `access[host]` 区分 `ssh` 和 `slurm`。SSH 授权影响受管公钥和 Remote Files。Slurm 授权用于生成 OOD 菜单及记账关联，直接提交同样受 Slurm 检查。

<a id="registry"></a>
<a id="控制节点用户清单迁移"></a>
<a id="已初始化的-json-清单升级"></a>
<a id="首次从旧版-ansible-变量导入"></a>

## 控制节点用户清单

首次从旧变量导入、升级旧 JSON 或修复 ACL，请看[用户清单初始化与迁移](registry.md)。下面说明已有集群如何选择部署范围。

### 保存与部署

`tools/epic_user.py` 在控制节点持有文件锁，校验后原子替换清单。部署时将完整的 `epic_registry` 和本次 `epic_plan` 写到临时请求，交给 Ansible。`ansible/vars/users.yml` 默认读取基线，部署请求则通过额外变量覆盖这份输入。

| `/srv/epic/registry/` 内的文件 | 回答的问题 |
| --- | --- |
| `registry.yml`、`history.jsonl` | 谁在什么时候保存了什么？当前希望集群变成什么样？ |
| `applied.yml` | 最近一次成功部署的基线是什么？还有哪些 `deferred_hosts` 和 `pending` 任务？ |
| `inflight.yml`、`expiry-inflight.yml` | 哪次人工部署或自动回收中断了？哪些改动可能已部分生效？ |
| `snapshots/` | 当时提交给部署的清单内容是什么？快照不包含用户文件或密码。 |
| `web-deploy.yml` | 最近的网页检查或部署由谁发起，任务进行到了哪里？ |

检查不会推进基线。执行失败时保留重试范围，即使后来把用户改回原样，也可能需要重新校准。成功后写入快照和基线。只改变延后选择、没有实际用户任务时，工具也可以单独保存选择。

**遇到部署中断时，保留重试文件。** 先排除失败原因，再让管理员[重新预览并检查](../admin/users.md#部署失败或中断)。独立基础设施剧本不共享用户工具的文件锁，避免并发执行。
{: .pg-warn }

### 为什么有时要处理多名用户

- 新用户需要创建身份和配额。只修改某台机器的 Slurm 提交权限时，身份和 SSH 通常无需重新同步。计算全局组成员和 Slurm 策略时仍需完整名单。
- 首次部署、调整受管组定义或指定 `--full` 会扩大范围。已有延后和中断记录也可能把之前的任务带入计划。全量用户校准不会重装门户或发布配额采集器。
- 恢复离线节点时，`ssh_key_source_users` 单列需要读取现有公钥的用户，`ssh_users` 只处理本机授权，`ood_remote_users` 管理控制节点上的 Remote Files 和停用登录。缺少需要的公钥时停止，避免为补同步重新生成密钥。旧版重试记录没有区分这些范围，首次重试仍可能检查控制节点。
- `--defer` 持续延后指定计算节点的本地任务，`--full` 也不会解除。恢复时用 `--resume`，或在网页取消勾选，详见[离线节点的延后与恢复](../admin/users.md#离线节点的延后与恢复)。

### 账户到期检查

`epic-user-expire.timer` 在北京时间每天 00:05 触发。错过执行后会补跑，服务失败后每隔 15 分钟重试。清单按北京时间判断日期，Linux shadow 使用 UTC 日期。定时器延迟或节点离线时，实际限制可能晚于日期边界。

1. 自动回收以已部署的有效期为准。`disabled` 记录人工停用，`expired_users` 记录自然到期。回收继承延后节点，不重放人工编辑。
2. 先在控制节点移除 OOD 登录，将关联的 `MaxSubmitJobs` 设为 0 并读回，再限定用户名和 `PENDING` 状态取消排队作业。保留关联，让已运行的作业结束。
3. 处理计算节点的身份和访问。续期后先同步授权，成功后才解除提交限制。管理员还需按需[重新设置 OOD 密码](../admin/commands.md#修改-ood-密码)。

集群把用户关联的 `MaxSubmitJobs` 留给到期机制。其他策略如果写入该字段，非预期数值会让任务停止，同样的 0 值则无法区分来源。遇到异常时，由超级管理员检查以下记录。

```bash
systemctl status epic-user-expire.timer
sudo journalctl -u epic-user-expire.service -n 50
sudo epic-user expire --check
sacctmgr -nP show assoc WOPLimits format=User,Account,Partition,MaxSubmitJobs
```

## 收敛顺序

`playbooks/site.yml` 处理已具备基础运行环境的集群。先同步身份，再分发 SSH 公钥。配置记账服务并建立 Account、QoS 和 Association 后，才能发布管理员权限和 Slurm 提交限制。Grafana 先于监控，随后发布 OOD 和磁盘配额。完整顺序与执行示例见[实验室部署操作](../other/01-lab-deployment.md)。

新增机器先走[接入清单](07-add-node-checklist.md)。修改 OOD 地址或 HTTPS 端口时，在 `inventory/group_vars/all/ood.yml` 核对 `ood_server_address` 和 `ood_https_port`，通过角色更新，避免手工修改 Apache 的 `ports.conf` 或生成的 `ood-portal.conf`。
