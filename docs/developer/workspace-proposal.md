---
layout: default
title: 工作盘目录与权限
parent: 安装与维护参考
grand_parent: 超级管理员
nav_order: 9
---

# 工作盘目录与权限

**当前仅 3090-01 启用。** Ansible 的 `workspace` 角色准备本地目录、权限和缓存路径。Miniconda 按[装机教程](07-add-node-checklist.md#miniconda)手动安装，项目环境由用户自己创建。A100 保留原布局，两台 4070 跳过。

## 用户从哪里开始

以下用 `alice` 和 `EPIC-RL` 举例。角色创建个人工作目录，`demo` 项目由用户自行放入。

```text
/workspace/
├── users/alice/                    个人工作目录，也是 Jupyter 起点
│   ├── projects/demo/              代码、配置、runs/、临时文件
│   ├── envs/                       本人的 Conda 环境
│   └── .cache/                     备用个人缓存
├── groups/EPIC-RL/                 组内协作
│   ├── datasets/                   组内复用的数据集
│   └── models/                     组内复用的模型权重
└── shared/                         只在本节点共享
    ├── wheels/                     管理员发布，用户只读
    ├── pip/                        缓存组共同读写
    └── conda/pkgs/                 缓存组共同读写
```

例如 Alice 在两个组都有项目，两个项目都放在自己的 `projects/` 下，直接读取对应组的数据。换组无需搬个人环境。同一节点上，第二个人使用相同数据集时直接读同一份。数据按版本放置，避免覆盖正在使用的文件。

启动 Jupyter 前在表单填写 `/workspace/users/alice/projects`，没有工作盘时用本机主目录。自定义路径必须已存在于目标节点。项目代码需要另行同步。

## Ansible 管到哪一层

新机按[工作盘初始化](07-add-node-checklist.md#init-workspace)操作。主机变量 `workspace_enabled: true` 启用工作盘，默认使用个人缓存。3090-01 另设 `workspace_shared_cache_enabled: true`，允许本机所有启用账号跨项目组复用缓存。已有用户的节点可在控制节点的 `ansible/` 下单独预检并发布。以下命令只选择 3090。

```bash
sudo ansible-playbook playbooks/users.yml --tags workspace --limit epic-cluster-compute-3090-01 --check
sudo ansible-playbook playbooks/users.yml --tags workspace --limit epic-cluster-compute-3090-01
```

确认 `workspace` 任务实际执行，重复发布应为 `changed=0`。如需恢复个人缓存，保留 `workspace_enabled: true`，关闭共享缓存开关并重新发布。Ansible 将缓存组管理的两个目录权限收紧为 `0700`，保留原有文件和属组。新登录会话将使用个人缓存。

| 路径 | 属主和权限 | 管理方式 |
| --- | --- | --- |
| `users/`、`groups/` | `root:root 0755` | 所有人可以列出用户名和组名，只有管理员能创建这些目录下的一级条目 |
| `users/<用户名>/` | `用户:个人组 0700` | Ansible 创建，内部目录和文件由用户管理 |
| `groups/<组名>/` | `root:项目组 2750` | 组员可读，只有管理员能创建组级入口 |
| 组内 `datasets/`、`models/` | `root:项目组 3770` | 组员可发布，继承组名，限制互删顶层条目。发布者应保证组员可读，目录可遍历 |
| `shared/`、`shared/wheels/`、`shared/conda/` | `root:root 0755` | 仅管理员可在这些目录下创建条目 |
| 启用共享的 `shared/pip/`、`shared/conda/pkgs/` | `root:epic-workspace-cache 2770` | 继承缓存组，默认 ACL 允许组员读写，其他用户无权访问 |

1. 在 `users.yml` 的 `identity` 之后运行 `workspace` 角色，首次部署和日常 `epic-user apply` 复用同一入口。直接读取现有 `access_groups` 和 `identity_users`，不用另抄组名或另建用户清单。
2. 启用的主机必须确认 `/workspace` 是可写的独立挂载点。挂载丢失、受管路径是链接或个人目录归属冲突时，停止并报告。只管理表中的目录，不递归改属主，不跟随用户创建的链接。
3. 初次创建时以用户身份准备 `projects/`、`envs/` 和 `.cache/`。后续同步只补缺失项。停用账号保留数据，组员变更沿用 Linux 组权限。组内文件仍按实际文件属主计入用户配额。

## 怎样复用缓存

启用共享缓存后，Ansible 根据 `cluster_users` 将所有启用账号同步到本机的 `epic-workspace-cache` 组。用户重新登录后，`/etc/profile.d/epic-workspace.sh` 将 `PIP_CACHE_DIR` 和 `CONDA_PKGS_DIRS` 指向上表的共享缓存。非登录作业要在计算节点加载该脚本。未取得组权限或对应目录不可写时，脚本使用个人缓存。

`CONDA_ENVS_PATH` 始终指向个人 `envs/`。使用共享缓存时，`CONDA_ALWAYS_COPY=true` 让 Conda 安装时复制包文件，避免缓存和环境通过硬链接共享可修改的文件。已有环境不变。

**缓存组成员可以替换缓存内容。** 管理员安装软件时使用独立的受信任缓存。安装私有包或不信任其他组员时，先[切换到个人缓存](../user/05-storage.md#workspace-cache)。共享缓存由管理员统一清理。

### 验证跨用户复用

在同一节点用两个普通账号重新登录，各自使用空的个人环境。让第一个账号先安装缓存中没有的公开包，再由第二个账号从同一来源安装相同版本和构建。

- 使用 pip 时，检查第二次安装日志中 `.whl` 文件是否显示 `Using cached`。仅命中索引或元数据不足以证明包文件已复用。
- 使用 Conda 时，让第二个账号用 `--offline` 创建环境并验证包可用。用 `stat -c '%d:%i %n'` 比较缓存和环境中的同一普通文件，两者的设备号与 inode 组合应不同。

## 旧布局的兼容

A100 单独安排迁移。旧的 `/workspace/{envs,data,runs,temp}/<组>/<用户>` 和缓存路径继续可用，逐个项目切换脚本。已有 Conda 环境保留原路径，需要迁移时按环境清单重建。验证通过前不移动旧数据、不清空缓存。
