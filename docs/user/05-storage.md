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

登录后个人环境目录为 `$EPIC_WORKSPACE/envs`，缓存位于 `$EPIC_WORKSPACE/.cache`。在已有终端或手写的 Slurm 脚本中执行以下命令加载路径。个人环境需要自行创建。

```bash
source /etc/profile.d/epic-workspace.sh
echo "$EPIC_WORKSPACE" "$PIP_CACHE_DIR" "$CONDA_ENVS_PATH" "$CONDA_PKGS_DIRS"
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

以下示例仅用于 A100 的原有布局。3090 使用前面的个人缓存路径，跳过本节。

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

在 OOD 首页的 **Disk Quotas** 查看用量。清理可重新下载的缓存后，刷新页面查看释放的空间。

| 清理范围 | 命令 |
| --- | --- |
| pip 缓存 | `python -m pip cache purge` |
| conda 缓存 | `conda clean --all` |
