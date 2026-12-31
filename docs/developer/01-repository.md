---
layout: default
title: 仓库与变更规则
parent: 修改集群配置和应用
grand_parent: 超级管理员
nav_order: 1
---

# 仓库与变更规则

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

## 本地验证

在仓库根目录执行。测试应显示 `OK`，格式检查应无输出。

```bash
python3 -m unittest discover -s tests
git diff --check
```

## Pull Request

提交代码、相关测试和文档。在 Pull Request 中说明改动的组件、使用方式和验证结果。
