---
layout: default
title: 存储与运行环境
parent: 用户指南
nav_order: 10
---

# 存储与运行环境

在控制节点上传了脚本，换到计算节点却找不到？先在两个终端分别执行 `hostname` 和 `pwd`。两台主机可以有完全相同的路径，里面的文件却各自独立。

## 存储位置

| 存放位置 | 谁能读到 | 适合存什么 |
| --- | --- | --- |
| `/home/你的用户名` | 当前主机上的你 | 小脚本、配置、少量笔记本。留意个人配额。 |
| OOD 个人共享目录 | 你在控制节点和计算节点上都能访问 | Job Composer 作业、项目脚本、小型配置和少量日志。 |
| `/workspace` | 目标节点本地，按目录权限访问 | 运行环境、缓存、数据集副本、训练产生的中间文件。 |

**重要结果及时另存一份。** A100 的 `/workspace` 由 4 块数据盘组成 RAID0，不提供冗余。坏一块盘就可能丢失整个阵列的数据。请将无法重建的文件复制到独立存储并检查副本。共享 `/data` 在正式启用前不要用作实验路径。
{: .pg-warn }

<a id="ood-files"></a>

## 让脚本和小日志在两边都能读到

在[控制节点终端](07-cmd-access.md)打开自己的 OOD 目录。下列命令会显示共享目录和已有的应用子目录。

```bash
shared="/srv/epic/ood/users/$USER/ondemand/data/sys"
printf '%s\n' "$shared"
ls -la "$shared"
```

`myjobs/` 供 Job Composer 使用，`dashboard/projects/` 存放 Project Manager 创建的项目。保留应用生成的目录结构。自己用 `sbatch` 时，可以另建一个小目录来收日志，见[第一个批处理作业](first-batch.md)。

若要从本机传文件到指定计算节点，有该节点 SSH 权限时可用 OOD 的 **Remote Files** 或 [scp](06-ssh-connect.md#transfer)。只有 Slurm 权限时，可以通过 [Project Manager](project-manager.md#create) 上传小脚本和配置，再在目标节点的 [Shell](interactive-apps.md) 中读取共享路径。

## 推荐目录

先在目标计算节点确认有可用的 `/workspace` 和写入权限。把下面的 `<group>` 和 `<user>` 换成实际用户组与用户名。每次实验用一个单独的运行目录，重试时就不会覆盖上次的结果。

```text
/workspace/envs/<group>/<user>/    Python 环境
/workspace/data/<group>/<user>/    数据集副本
/workspace/runs/<group>/<user>/    日志、模型和实验结果
/workspace/temp/<group>/<user>/    可再生成的临时文件
```

切换到另一台计算节点时，先检查目标路径和环境。即使新节点也有 `/workspace`，还需要在那里重新准备文件。

## 设置 pip 和 conda 缓存

默认缓存容易占满主目录。以下命令在**运行程序的计算节点**执行。先确认缓存根目录可用，再创建属于自己的子目录。遇到权限错误时，换到自己在 `/workspace` 下可写的目录，并同步修改下面的路径。

```bash
mkdir -p "/workspace/.pip-cache/$USER" "/workspace/.conda-cache/$USER"
```

### pip

当前终端或作业脚本里可以用环境变量指定缓存。第二行应显示你设置的目录。

```bash
export PIP_CACHE_DIR="/workspace/.pip-cache/$USER"
python -m pip cache dir
```

要在该主机上长期使用这个位置，可将上面的 `export` 放到 `~/.bashrc`，或运行一次 `python -m pip config set global.cache-dir "/workspace/.pip-cache/$USER"`。批处理脚本需要的设置建议在脚本中明确写出。

### conda

包缓存与环境本身占用两份空间。下面先配置缓存，再用绝对路径创建环境。把 `EPIC-RL` 换成自己的用户组，并确认父目录可写。

```bash
conda config --add pkgs_dirs "/workspace/.conda-cache/$USER"
conda config --show pkgs_dirs
envdir="/workspace/envs/EPIC-RL/$USER"
mkdir -p "$envdir"
conda create --prefix "$envdir/demo" python=3.11
conda activate "$envdir/demo"
command -v python
```

若更习惯 `conda create -n demo`，可在创建前用 `conda config --add envs_dirs "$envdir"` 设置按名称创建环境的目录。提交作业前，确认脚本已加载本机的 conda 初始化脚本，并激活正确路径的环境。

## 检查和清理

从 OOD 首页 **Disk Quotas** 找到报警的主机和路径。在那台主机上检查，`df` 看整个文件系统，`quota` 看你的配额，`du` 看个人缓存大小。

```bash
hostname
df -h "$HOME" /workspace
quota -s
du -sh "$HOME/.cache" "/workspace/.pip-cache/$USER" "/workspace/.conda-cache/$USER"
```

只清理确认能重新下载的缓存。`python -m pip cache purge` 会清空当前 pip 缓存。conda 可先用 `conda clean --all --dry-run` 阅读清单，确认后再执行 `conda clean --all`。清理后仍无法写入时，按[磁盘空间不足](../troubleshooting/05-disk-space.md)检查配额、可用空间和文件数量。
