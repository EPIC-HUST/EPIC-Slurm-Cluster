---
layout: default
title: 存储与运行环境
parent: 一般用户
nav_order: 11
---

# 存储与运行环境

## 存储位置

| 存放位置 | 谁能读到 | 适合存什么 |
| --- | --- | --- |
| `/home/你的用户名` | 当前主机上的你 | 小脚本、配置、少量笔记本。留意个人配额。 |
| OOD 个人共享目录 | 你在控制节点和计算节点上都能访问 | Job Composer 作业、项目脚本、小型配置和少量日志。 |
| `/workspace`（有此挂载的主机） | 目标节点本地，按目录权限访问 | 运行环境、缓存、数据集副本、训练产生的中间文件。 |

**重要结果及时另存一份。** A100 的 `/workspace` 由 4 块数据盘组成 RAID0，不提供冗余。坏一块盘就可能丢失整个阵列的数据。请将无法重建的文件复制到独立存储并检查副本。共享 `/data` 在正式启用前不要用作实验路径。
{: .pg-warn }

<a id="ood-files"></a>

## 让脚本和小日志在两边都能读到

在[控制节点终端](07-cmd-access.md)进入共享目录。

```bash
shared="/srv/epic/ood/users/$USER/ondemand/data/sys"
cd "$shared"
pwd
```

`myjobs/` 供 Job Composer 使用，`dashboard/projects/` 存放 Project Manager 创建的项目。保留应用生成的目录结构。自己用 `sbatch` 时，可以另建一个小目录来收日志，见[第一个批处理作业](first-batch.md)。

## 推荐目录

### A100-01 和 3090-01

在 Jupyter 表单填 `/workspace/users/你的用户名/projects`。个人目录默认仅本人可进入。用 `ls /workspace/groups` 查看组名，用 `id -nG` 确认自己的组。组员可进入 `/workspace/groups/组名/datasets` 和 `/workspace/groups/组名/models`。两台机器的工作盘相互独立。

A100 上原有的 `/workspace/{envs,data,runs,temp}/<组>/<用户>` 和旧缓存仍保留。已有作业可以继续使用原路径。4070 上的小实验可用 `$HOME/epic-fit`。

<a id="workspace-cache"></a>

## 设置 pip 和 conda 缓存

A100-01 和 3090-01 各自在本机共享 pip 和 Conda 包缓存。**配置更新后请重新登录**，让新会话取得缓存组权限并避免继承旧变量。终端和 `sbatch` 作业都直接读取本机配置，无需加载工作盘脚本或导出缓存变量。

在计算节点上检查实际路径。

```bash
/usr/local/miniconda3/bin/python -m pip cache dir
conda config --show envs_dirs pkgs_dirs always_copy
readlink -f "/workspace/shared/conda/by-user/$USER"
```

pip 默认使用 `/workspace/shared/pip`。Conda 的 `pkgs_dirs` 中，每人的 `by-user` 入口都指向 `/workspace/shared/conda/pkgs`，另有个人目录 `~/.conda/pkgs`。若旧路径仍排在前面，检查自己的 `~/.condarc`、`~/.bashrc` 和作业脚本。个人配置、继承的环境变量或命令行选项可能改变默认值。

**其他项目组的用户也能读写共享缓存。** 安装私有包或不信任缓存内容时，pip 单次安装可加 `--no-cache-dir`。Conda 会合并多处配置，安装前务必确认 `pkgs_dirs` 只包含可信的个人目录。

<a id="conda"></a>

### 创建和激活 Conda 环境

按名称创建环境时，系统默认依次使用 `/workspace/users/你的用户名/envs` 和 `~/.conda/envs`。环境仍归个人使用，Conda 默认复制包文件，避免共享缓存的后续改动影响已安装的文件。

```bash
conda create -n demo python=3.11
conda activate demo
command -v python
```

批处理脚本中先初始化 Conda，再激活环境。使用 A100 上已有环境时，可将 `demo` 换成原环境的绝对路径，例如 `"/workspace/envs/EPIC-RL/$USER/demo"`。

```bash
source /usr/local/miniconda3/etc/profile.d/conda.sh
conda activate demo
```

## 检查和清理

在 OOD 首页的 **Disk Quotas** 查看用量。用 `python -m pip cache dir` 和 `conda config --show pkgs_dirs` 核对缓存路径。只清理自己的缓存，`/workspace/shared/` 下的缓存由管理员统一维护。
