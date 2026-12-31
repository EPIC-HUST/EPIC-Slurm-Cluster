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
│   └── .cache/                     pip/、conda/pkgs/ 等个人缓存
├── groups/EPIC-RL/                 组内协作
│   ├── datasets/                   组内复用的数据集
│   └── models/                     组内复用的模型权重
└── shared/                         管理员发布，全节点用户只读
    ├── wheels/                     按实验环境版本分目录的 Python 安装包
    └── conda/pkgs/                 常用 Conda 包
```

例如 Alice 在两个组都有项目，两个项目都放在自己的 `projects/` 下，直接读取对应组的数据。换组无需搬个人环境。同一节点上，第二个人使用相同数据集时直接读同一份。数据按版本放置，避免覆盖正在使用的文件。

启动 Jupyter 前在表单填写 `/workspace/users/alice/projects`，没有工作盘时用本机主目录。自定义路径必须已存在于目标节点。项目代码需要另行同步。

## Ansible 管到哪一层

新机按[工作盘初始化](07-add-node-checklist.md#init-workspace)操作。已有用户的节点可在 `host_vars` 设置 `workspace_enabled: true` 后，单独预检并发布工作目录。以下在控制节点的 `ansible/` 下执行，仅选择 3090。

```bash
sudo ansible-playbook playbooks/users.yml --tags workspace --limit epic-cluster-compute-3090-01 --check
sudo ansible-playbook playbooks/users.yml --tags workspace --limit epic-cluster-compute-3090-01
```

确认 `workspace` 任务实际执行，重复发布应为 `changed=0`。未启用的主机跳过。撤销开关只停止后续管理，保留原有目录和配置。

| 路径 | 属主和权限 | 管理方式 |
| --- | --- | --- |
| `users/`、`groups/` | `root:root 0755` | 所有人可以列出用户名和组名，只有管理员能创建这些目录下的一级条目 |
| `users/<用户名>/` | `用户:个人组 0700` | Ansible 创建，内部目录和文件由用户管理 |
| `groups/<组名>/` | `root:项目组 2750` | 组员可读，只有管理员能创建组级入口 |
| 组内 `datasets/`、`models/` | `root:项目组 3770` | 组员可发布，继承组名，限制互删顶层条目。发布者应保证组员可读，目录可遍历 |
| `shared/` 及软件包目录 | `root:root 0755` | 仅管理员发布，包文件供用户读取 |

1. 在 `users.yml` 的 `identity` 之后运行 `workspace` 角色，首次部署和日常 `epic-user apply` 复用同一入口。直接读取现有 `access_groups` 和 `identity_users`，不用另抄组名或另建用户清单。
2. 启用的主机必须确认 `/workspace` 是可写的独立挂载点。挂载丢失、受管路径是链接或个人目录归属冲突时，停止并报告。只管理表中的目录，不递归改属主，不跟随用户创建的链接。
3. 初次创建时以用户身份准备 `projects/`、`envs/` 和 `.cache/`。后续同步只补缺失项。停用账号保留数据，组员变更沿用 Linux 组权限。组内文件仍按实际文件属主计入用户配额。

## 怎样复用缓存

目前个人下载不会自动发布给他人。公共目录初始为空，仅供放置指定的公共包。下面的设置可以让同一用户的多个环境复用下载。

| 使用场景 | 默认行为 | 复用范围 |
| --- | --- | --- |
| pip 日常安装 | `PIP_CACHE_DIR` 指向个人 `.cache/pip` | 同一用户的多个环境 |
| pip 固定实验环境 | 管理员按锁定依赖预下载完整 wheel 集合，按 Python 和 CUDA 版本分目录。指定集合安装时用 `--no-index --find-links`，平时保留联网安装 | 同一节点上的多名用户 |
| Conda | `envs_dirs` 指向个人 `envs/`。`pkgs_dirs` 依次配置预热的只读公共包目录和个人可写目录。缺包时写入个人缓存 | 公共包复用下载，个人缓存与环境在同一卷时可尽量用硬链接 |
| 大型数据集和模型 | 在组内按名称和版本保存一份，训练配置直接引用。个人令牌、登录信息留在本人目录 | 同组用户和项目 |

SSH 登录时自动加载 `/etc/profile.d/epic-workspace.sh`。非登录 Shell 和自写批处理脚本需在计算节点加载该文件。脚本按当前账号设置 `EPIC_WORKSPACE`、`PIP_CACHE_DIR`、`CONDA_ENVS_PATH`、`CONDA_PKGS_DIRS`，不会安装任何软件。已有运行进程的环境保持不变。

参考 [Conda 环境和包目录](https://docs.conda.io/projects/conda/en/stable/user-guide/configuration/custom-env-and-pkg-locations.html) 与 [pip 本地安装包用法](https://pip.pypa.io/en/stable/user_guide/#installing-from-local-packages)。

### 自动跨用户复用下载（未部署）

建议给 PyPI 和实际使用的 Conda 渠道配置同一个内网仓库服务的不同代理入口。用户仍自行安装。第一个人请求某个包文件时，服务从指定上游下载并缓存。其他用户请求同一来源的同一文件时从缓存读取。只有服务账号能写入缓存，普通用户不能替换公共包。管理员按来源配置，按容量清理，无需逐包下载。

先只让 3090 的两个用户试用，用各自空的个人缓存安装相同版本，核对第二次请求命中代理、上游包文件仅下载一次。索引元数据可能仍需刷新。不同平台或 CUDA 构建的文件分别缓存。直接 URL、私有源和本地构建不自动纳入。

可参考 [Nexus Repository 代理缓存](https://help.sonatype.com/en/repository-types.html)、[PyPI](https://help.sonatype.com/en/configure-pypi-with-nexus.html) 和 [Conda](https://help.sonatype.com/en/configure-conda-with-nexus.html) 配置。

## 旧布局的兼容

A100 单独安排迁移。旧的 `/workspace/{envs,data,runs,temp}/<组>/<用户>` 和缓存路径继续可用，逐个项目切换脚本。已有 Conda 环境保留原路径，需要迁移时按环境清单重建。验证通过前不移动旧数据、不清空缓存。
