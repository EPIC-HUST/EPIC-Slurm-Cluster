---
layout: default
title: 仓库与变更规则
parent: 开发者指南
nav_order: 1
---

# 仓库与变更规则

先判断这次需要改动的是**某个人的授权**，还是**所有用户共用的配置**。前者通常由管理员在 [User Management](../admin/users.md) 里处理，后者才需要跟踪仓库里的文件。

## 主要目录

| 我要查的行为 | 先看这里 |
| --- | --- |
| 主机分组、连接参数、硬件和服务变量 | `ansible/inventory/hosts.yml`、`host_vars/` 和 `group_vars/` |
| 分区、记账账户与服务质量策略 | `ansible/vars/slurm_partitions.yml`、`slurm_accounts.yml`、`slurm_qos.yml` |
| 管理员名单和实际授予的权限 | `ansible/vars/administrators.yml` 和 `ansible/roles/cluster_operator/` |
| 用户编辑、校验、增量部署和到期 | `tools/epic_user.py`、`ansible/playbooks/user_onboarding.yml` |
| 部署顺序、计算计划、写入配置 | `ansible/playbooks/`、`ansible/filter_plugins/`、`ansible/roles/` |
| OOD 首页与通知 | `ansible/roles/ood_controller/` |
| 交互应用、链接应用、用户管理页面 | `apps/IAPP_*/`、`apps/LINK_*/`、`apps/epic_users/` |
| 文档、测试与身份清单检查 | `docs/` 和 `tests/` |

`ansible/vars/users.yml` 负责加载控制节点上已经部署的清单。用户记录保存在 `/srv/epic/registry/`，仓库里的分区定义也不再列出每个用户。需要追查一次授权何时生效，请对照[清单、基线和操作日志](02-ansible.md#保存与部署)。
{: .pg-note }

## 本地验证

在仓库根目录运行 Python 测试。用户工具、身份、Slurm 关联、配额、监控和 OOD 等测试位于 `tests/`，按改动范围查看对应的测试结果。

```bash
python3 -m unittest discover -s tests
git diff --check
```

涉及现有集群身份时，由有权读取清单的维护者在控制节点仓库根目录运行以下检查。测试用例验证程序逻辑，这条命令核对实际清单和 inventory 中的身份约束。

```bash
sudo python3 tests/validate_identity_manifest.py /srv/epic/registry/registry.yml ansible/inventory/hosts.yml
```

## Pull Request

在同一份变更中更新受影响的测试和文档。评审者需要知道修改动机、受影响的用户或节点、已通过的检查，以及发布时还需要验证什么。

以交互应用新增参数为例，写清表单默认值、实际生成的 Slurm 参数和旧配置如何处理。说明是否需要重启用户的 Web Server，并给出[从 OOD 验证一次作业](03-apps.md)的步骤。尚未在目标节点验证的项目单独列出。

提交前检查暂存区。不要把 Vault 密码、私钥、`authorized_keys`、用户清单、会话令牌或运行中的临时文件带进仓库。日志和截图也要检查。
