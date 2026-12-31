---
layout: default
title: 工作盘目录与权限
parent: 安装与维护参考
grand_parent: 超级管理员
nav_order: 9
---

# 工作盘目录与权限

**A100-01 和 3090-01 使用相同配置，各自在本机共享缓存。** Ansible 的 `workspace` 角色准备目录、权限和 pip、Conda 配置。Miniconda 按[装机教程](07-add-node-checklist.md#miniconda)手动安装，项目环境由用户自己创建。两台 4070 跳过。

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
    └── conda/
        ├── by-user/alice           管理员维护的链接，指向 ../pkgs
        └── pkgs/                   缓存组共同读写
```

例如 Alice 在两个组都有项目，两个项目都放在自己的 `projects/` 下，直接读取对应组的数据。换组无需搬个人环境。同一节点上，第二个人使用相同数据集时直接读同一份。数据按版本放置，避免覆盖正在使用的文件。

启动 Jupyter 前在表单填写 `/workspace/users/alice/projects`，没有工作盘时用本机主目录。自定义路径必须已存在于目标节点。项目代码需要另行同步。

## Ansible 管到哪一层

新机按[工作盘初始化](07-add-node-checklist.md#init-workspace)操作。A100-01 和 3090-01 的主机变量均设为 `workspace_enabled: true` 和 `workspace_shared_cache_enabled: true`。已有用户的节点可在控制节点的 `ansible/` 下单独预检并发布。以下命令只选择这两台。

```bash
nodes=epic-cluster-compute-a100-01,epic-cluster-compute-3090-01
sudo ansible-playbook playbooks/users.yml --tags workspace --limit "$nodes" --check
sudo ansible-playbook playbooks/users.yml --tags workspace --limit "$nodes"
```

确认 `workspace` 任务实际执行，重复发布应为 `changed=0`。若下表中的 pip 或 Conda 配置文件已有不同内容，预检会停止，先核对原配置。恢复个人缓存时，保留 `workspace_enabled: true`，关闭共享缓存开关并重新发布。Ansible 移除受管配置和缓存链接，将两个共享缓存目录的权限收紧为 `0700`，保留原有文件和属组。

| 路径 | 属主和权限 | 管理方式 |
| --- | --- | --- |
| `users/`、`groups/` | `root:root 0755` | 所有人可以列出用户名和组名，只有管理员能创建这些目录下的一级条目 |
| `users/<用户名>/` | `用户:个人组 0700` | Ansible 创建，内部目录和文件由用户管理 |
| `groups/<组名>/` | `root:项目组 2750` | 组员可读，只有管理员能创建组级入口 |
| 组内 `datasets/`、`models/` | `root:项目组 3770` | 组员可发布，继承组名，限制互删顶层条目。发布者应保证组员可读，目录可遍历 |
| `shared/`、`shared/wheels/`、`shared/conda/` | `root:root 0755` | 仅管理员可在这些目录下创建条目 |
| 启用共享的 `shared/pip/`、`shared/conda/pkgs/` | `root:epic-workspace-cache 2770` | 继承缓存组，默认 ACL 允许组员读写，其他用户无权访问 |

1. 在 `users.yml` 的 `identity` 之后运行 `workspace` 角色，首次部署和日常 `epic-user apply` 复用同一入口。直接读取现有 `access_groups` 和 `identity_users`，不用另抄组名或另建用户清单。
2. 部署前确认 `/workspace` 是可写的独立挂载点，属主和权限为 `root:root 0755`。挂载丢失、受管目录是链接或个人目录归属冲突时，停止并报告。不要递归修改盘内属主或权限。
3. 初次创建时以用户身份准备 `projects/`、`envs/` 和 `.cache/`。后续同步只补缺失项。停用账号保留数据，组员变更沿用 Linux 组权限。组内文件仍按实际文件属主计入用户配额。

## 怎样复用缓存

Ansible 根据 `cluster_users` 将所有启用账号同步到本机的 `epic-workspace-cache` 组。pip 和 Conda 直接读取本机配置，非登录作业也无需加载脚本。`/etc/profile.d/epic-workspace.sh` 仅为旧脚本保留 `EPIC_WORKSPACE`。

| 配置文件 | 默认值 |
| --- | --- |
| `/etc/pip.conf` | `global.cache-dir` 为 `/workspace/shared/pip` |
| `/root/.config/pip/pip.conf` | root 单独使用 `/root/.cache/pip`。root 以 `--isolated` 运行 pip 时会忽略个人配置，须加 `--no-cache-dir` |
| `/etc/conda/condarc.d/epic-workspace.yaml` | `envs_dirs` 依次为 `/workspace/users/${USER}/envs`、`~/.conda/envs`。`pkgs_dirs` 依次为 `/workspace/shared/conda/by-user/${USER}`、`~/.conda/pkgs`。`always_copy: true` 避免新安装的环境文件与缓存共用硬链接 |

Conda 会合并不同配置文件的目录列表。为隔离 root 的缓存，系统配置通过用户名选择入口。链接由 root 维护，`by-user/root` 指向 `/root/.conda/pkgs`，普通账号的入口都指向 `../pkgs`。用普通账号执行 `readlink -f "/workspace/shared/conda/by-user/$USER"` 应得到 `/workspace/shared/conda/pkgs`。

**缓存组成员可以替换缓存内容。** 管理员安装软件和用户安装私有包时应使用独立的可信缓存，先[检查实际路径](../user/05-storage.md#workspace-cache)。管理员避免使用 `sudo -E`，以免继承用户的缓存设置。共享缓存由管理员统一清理。

<a id="cache-verification"></a>

### 跨用户缓存验收

**2027-01-01（北京时间）**　A100-01（Conda 25.7.0）和 3090-01（Conda 26.10.0）均通过原生配置验收。每台覆盖 54 个启用账号、6 个项目组。再次应用 Ansible 均为 `changed=0`，常规 `sudo` 下 root 的两种缓存均指向私有目录。

每台节点从 EPIC-RL 和 CGCL 各选一个普通账号，使用临时 `HOME` 和实际共享缓存，不加载登录脚本，不设置缓存变量。第一个账号安装后关闭本机测试源，换第二个账号安装，再交换顺序复测。两轮中 pip 均对 wheel 显示 `Using cached`，Conda 按包名加 `--offline` 安装成功，环境与缓存中的对应文件 inode 不同。未测试公网镜像或并发安装。

另在 A100-01 上以各账号本人权限，用本机 Conda 对比加入系统配置前后 18 份 `.condarc` 的解析结果。其中 17 份指定了 `envs_dirs`，原有目录的优先顺序全部保留。

## 旧布局的兼容

A100 保留原来的 `/workspace/{envs,data,runs,temp}/<组>/<用户>`、`.pip-cache`、`.conda-cache` 和个人配置。已有环境可按绝对路径激活。两台节点更新后都要重新登录并检查实际路径。用户的 `~/.condarc` 优先级高于系统配置，`~/.bashrc`、作业继承的变量和显式选项也可能覆盖默认值。
