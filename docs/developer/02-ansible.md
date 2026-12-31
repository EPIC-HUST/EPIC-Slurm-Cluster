---
layout: default
title: Ansible 架构
parent: 修改集群配置和应用
grand_parent: 超级管理员
nav_order: 2
---

# Ansible 架构

Ansible 运行在控制节点上。它从主机清单确定目标，按剧本依次检查和修改这些机器。要看懂一次部署，先找谁发起它、它读了哪份数据、它会动哪些主机。

## 数据流

| 入口 | 数据从哪里来 | 执行范围 |
| --- | --- | --- |
| 网页「保存到清单」或 `epic-user edit` | 控制节点 `registry.yml` | 校验并保存变更，尚未操作集群 |
| 网页「部署变更」或 `epic-user apply` | 选定版本的完整清单和按节点计算的计划 | `playbooks/user_onboarding.yml` 处理相关用户任务 |
| `epic-user expire` | 已部署的 `applied.yml` 和到期记录 | 处理到期及其重试，跳过未部署的编辑 |
| [管理员权限初始化](../other/bootstrap-ansible.md#node-ssh) | 控制节点现有的 administrator 公钥和计算节点本地授权 | 单独运行 `playbooks/bootstrap.yml`，逐台配置 SSH 和免密 sudo，保留 RDM 与工作站公钥 |
| 独立基础设施剧本 | 仓库的 inventory、变量及角色，涉及用户时默认读 `applied.yml` | 由各 play 的主机范围决定，不能依赖用户工具的延后选项 |

在 `ansible/` 下，`filter_plugins/` 负责计算，角色中的任务读取现状、做预检并执行变更，Jinja 模板生成服务配置。以分区授权为例，`vars/slurm_partitions.yml` 给出主机和分区的对应关系，用户的 `access[host]` 区分 `ssh` 和 `slurm`。SSH 授权影响受管公钥和 Remote Files。Slurm 授权用于生成 OOD 菜单及记账关联，直接提交同样受 Slurm 检查。

### 限定部署范围

`--limit` 对每个 play 单独生效。`slurm.yml` 用 `groups['compute_nodes']` 生成完整的节点和分区表，控制节点只对其中属于 `ansible_play_hosts_all` 的机器执行注册、GPU 数量和分区检查。`site.yml` 引用同一个剧本。

主机名映射、监控目标、NFS 导出、门户分区菜单和记账授权都描述集群的长期配置。临时排除主机时保留这些定义。新增检查时，区分在本机核对配置内容和逐台查询运行状态。后者按本次选中的主机执行。

<a id="registry"></a>
<a id="控制节点用户清单迁移"></a>
<a id="已初始化的-json-清单升级"></a>
<a id="首次从旧版-ansible-变量导入"></a>

## 控制节点用户清单

首次从旧变量导入、升级旧 JSON 或修复 ACL，请看[用户清单初始化与迁移](registry.md)。下面说明已有集群如何选择部署范围。

### 保存与部署

网页和命令行都写入 `registry.yml`。部署成功后，`applied.yml` 记录已生效的配置。

在代码里，`tools/epic_user.py` 用文件锁防止两个人同时覆盖清单。它把想要的完整名单和这一次具体要做的事情一起交给 Ansible，分别叫 `epic_registry` 和 `epic_plan`。只有这次部署请求会覆盖 `ansible/vars/users.yml` 默认读取的那份已部署名单。

| `/srv/epic/registry/` 内的文件 | 回答的问题 |
| --- | --- |
| `registry.yml`、`history.jsonl` | 谁在什么时候保存了什么？当前希望集群变成什么样？ |
| `applied.yml` | 最近一次成功部署的基线是什么？还有哪些 `deferred_hosts` 和 `pending` 任务？ |
| `inflight.yml`、`expiry-inflight.yml` | 哪次人工部署或自动回收中断了？哪些改动可能已部分生效？ |
| `snapshots/` | 当时提交给部署的清单内容是什么？快照不包含用户文件或密码。 |
| `web-deploy.yml` | 最近的网页检查或部署由谁发起，任务进行到了哪里？ |

检查不会推进基线。执行失败时保留重试范围，即使后来把用户改回原样，也可能需要重新校准。成功后写入快照和基线。只改变延后选择、没有实际用户任务时，工具也可以单独保存选择。

### 为什么有时要处理多名用户

- 新用户需要创建身份和配额。只修改某台机器的 Slurm 提交权限时，身份和 SSH 通常无需重新同步。计算全局组成员和 Slurm 策略时仍需完整名单。
- 首次部署、调整受管组定义或指定 `--full` 会扩大范围。已有延后和中断记录也可能把之前的任务带入计划。全量用户校准不会重装门户或发布配额采集器。
- 恢复离线节点时，`ssh_key_source_users` 单列需要读取现有公钥的用户，`ssh_users` 只处理本机授权，`ood_remote_users` 管理控制节点上的 Remote Files 和停用登录。缺少需要的公钥时停止，避免为补同步重新生成密钥。旧版重试记录没有区分这些范围，首次重试仍可能检查控制节点。
- `--defer` 持续延后指定计算节点的本地任务，`--full` 也不会解除。恢复时用 `--resume`，或在网页取消勾选，详见[离线节点的延后与恢复](../admin/index.md#离线节点的延后与恢复)。

### 账户到期检查

`epic-user-expire.timer` 在北京时间每天 00:05 触发。错过执行后会补跑，服务失败后每隔 15 分钟重试。清单按北京时间判断日期，Linux shadow 使用 UTC 日期。定时器延迟或节点离线时，实际限制可能晚于日期边界。

1. 自动回收以已部署的有效期为准。`disabled` 记录人工停用，`expired_users` 记录自然到期。回收继承延后节点，不重放人工编辑。
2. 先在控制节点移除 OOD 登录，将关联的 `MaxSubmitJobs` 设为 0 并读回，再限定用户名和 `PENDING` 状态取消排队作业。保留关联，让已运行的作业结束。
3. 处理计算节点的身份和访问。续期后先同步授权，成功后才解除提交限制。管理员还需按需[重新设置 OOD 密码](../admin/commands.md#修改-ood-密码)。

用户关联的 `MaxSubmitJobs` 由到期回收和恢复流程管理。

<a id="收敛顺序"></a>

## 整站部署顺序

[整站部署](06-superadmin.md#完整站点收敛)使用 `playbooks/site.yml`。新增机器时单独运行[主机名映射和管理登录剧本](07-add-node-checklist.md#controller-shell)。
