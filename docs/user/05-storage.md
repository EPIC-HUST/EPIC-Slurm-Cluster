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

### 3090-01

在 Jupyter 表单填 `/workspace/users/你的用户名/projects`。这个目录已经建好。`ls /workspace/users` 可列出用户名，个人目录默认仅本人可进入。用 `ls /workspace/groups` 查看组名，用 `id -nG` 确认自己的组。组员可进入 `/workspace/groups/组名/datasets` 和 `/workspace/groups/组名/models`。其他节点的文件不会自动出现在这里。

<a id="workspace-cache"></a>

**3090-01 试用跨用户共享 pip 和 Conda 缓存。** 默认在个人目录 `$EPIC_WORKSPACE/envs` 创建 Conda 环境。Conda 将包文件复制到环境中，避免共享缓存的后续改动影响已安装的文件。

首次加入 `epic-workspace-cache` 组后，请断开 SSH 再登录。登录时自动加载缓存路径。用 `sbatch` 提交非登录脚本时，把以下命令写在脚本内，让它们在计算节点上执行。

```bash
source /etc/profile.d/epic-workspace.sh
echo "$PIP_CACHE_DIR" "$CONDA_PKGS_DIRS"
```

共享缓存启用时，输出应为 `/workspace/shared/pip` 和 `/workspace/shared/conda/pkgs`。看到个人目录时，用 `id -nG` 检查当前会话是否已加入缓存组。

本机所有启用账号都能读写共享缓存，包括其他项目组的用户。安装私有包或不信任其他用户写入的内容时，请在加载上述脚本后切换到个人缓存。以下设置只对当前终端或作业及其子进程生效。

```bash
export PIP_CACHE_DIR="$EPIC_WORKSPACE/.cache/pip"
export CONDA_PKGS_DIRS="$EPIC_WORKSPACE/.cache/conda/pkgs"
```

### A100 和 4070

A100-01 的 `/workspace` 可存放环境、数据和结果。RTX4070 节点的小实验可用 `$HOME/epic-fit`。不同节点的主目录相互独立。

```text
/workspace/envs/<group>/<user>/    Python 环境
/workspace/data/<group>/<user>/    数据集副本
/workspace/runs/<group>/<user>/    日志、模型和实验结果
/workspace/temp/<group>/<user>/    可再生成的临时文件
```

## 设置 pip 和 conda 缓存

以下示例仅用于 A100 的原有布局。3090 用户跳过本节。

### pip

```bash
mkdir -p "/workspace/.pip-cache/$USER"
export PIP_CACHE_DIR="/workspace/.pip-cache/$USER"
python -m pip cache dir
```

最后一行应显示指定的缓存目录。

### conda

```bash
mkdir -p "/workspace/.conda-cache/$USER"
conda config --add pkgs_dirs "/workspace/.conda-cache/$USER"
conda config --show pkgs_dirs
```

### 创建 conda 环境

将 `EPIC-RL` 换成实际组名。

```bash
envdir="/workspace/envs/EPIC-RL/$USER"
mkdir -p "$envdir"
conda create --prefix "$envdir/demo" python=3.11
conda activate "$envdir/demo"
command -v python
```

`python` 应指向新环境下的 `bin/python`。在批处理脚本中按实际 conda 安装路径激活环境。

```bash
source /usr/local/miniconda3/etc/profile.d/conda.sh
conda activate "/workspace/envs/EPIC-RL/$USER/demo"
```

## 检查和清理

在 OOD 首页的 **Disk Quotas** 查看用量。用 `python -m pip cache dir` 和 `conda config --show pkgs_dirs` 核对缓存路径。只清理自己的缓存，`/workspace/shared/` 下的缓存由管理员统一维护。
