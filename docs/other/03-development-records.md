---
layout: default
title: 开发记录索引
parent: 附录
nav_order: 4
---

# 开发记录索引

拿到一条旧文档路径时，先在下表找当前操作说明。需要了解当时为什么这样部署，再去 Git 查原文。历史地址、版本和权限可能已发生变化。

## 已恢复内容的去向

| 原文件 | 当前去向 |
|---|---|
| `docs/ood-compute-runtime.md` | [手工软件准备](02-manual-software-bootstrap.md)、[计算节点环境](../developer/08-compute-node-environment.md) |
| `docs/slurm-stack-deployment-guide.md` | [实验室部署操作](01-lab-deployment.md)、[故障排查](../troubleshooting/index.md) |
| `docs/deployment.md`、`docs/quick_start.md`、`docs/sbatch.md` | 用户、管理员、开发者章节、[A100 节点基线](../developer/09-a100-node-baseline.md)及本章 |
| `docs/admin_doc.md`、`docs/developer_doc.md`、`docs/id_table.md` | [管理员指南](../admin/index.md)、[用户与组 ID 说明](../id_table_example.md)和[用户清单的数据流](../developer/02-ansible.md#数据流) |
| 2026-08-04 至 2026-08-19 被删的 9 份 plans/specs | 已按删除前原文恢复到 `docs/superpowers/`，不作为当前命令的权威来源 |
| Notion `A100 部署记录` | [A100 节点基线](../developer/09-a100-node-baseline.md)和[共享存储设计](../developer/10-shared-storage.md)。只迁移与当前配置一致的内容 |

## 从 Git 查看原文

大部分旧页面在文档重组提交 `9043058` 中删除。9 份开发记录已恢复。在仓库根目录运行以下命令可只读查看删除前的原文和删除记录。

```bash
git show 9043058^:docs/ood-compute-runtime.md
git show 9043058^:docs/slurm-stack-deployment-guide.md
git show 9043058^:docs/deployment.md
git log --all --diff-filter=D --summary -- docs
```

旧记录和 Notion 笔记用于追溯历史。需要把其中的操作重新写入手册时，先对照当前仓库配置和节点实况核实。保留原始设计和计划，避免把已停用的命令、临时地址或凭据写入公开页面。
