---
layout: default
title: 修改集群配置和应用
parent: 超级管理员
nav_order: 19
has_children: true
has_toc: false
---

<a id="开发者与超级管理员文档"></a>

<a id="开发者指南"></a>

# 修改集群配置和应用

按要修改的功能选择对应文件。

| 想改什么 | 从哪里读起 |
| --- | --- |
| 找配置、确定变更范围、准备评审 | [仓库与变更规则](01-repository.md) |
| 调整服务配置、用户同步范围或部署先后顺序 | [Ansible 架构](02-ansible.md) |
| 开发交互应用，排查表单选项与作业参数不一致 | [IAPP 开发](03-apps.md) |
| 增补教程、修正链接或修改主题 | [文档维护](04-documentation.md) |

如果只需要修复一位同学的权限，请按[一般管理员的授权步骤](../admin/index.md#修改权限)操作。需要更新所有人的应用时，改完仓库文件后按[发布步骤](../other/01-lab-deployment.md)把改动送到服务器。

## 从改动到验证

在仓库修改配置或模板并提交。按[发布变更](../other/01-lab-deployment.md)部署对应组件，用实际入口确认新设置已生效。
