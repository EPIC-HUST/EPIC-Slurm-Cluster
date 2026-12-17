---
layout: default
title: Slurm 命令输出截断与格式设置
parent: 故障排查
nav_order: 16
---

# Slurm 命令输出截断与格式设置

## 问题

分区名末尾多了一个 `+`，或优先级里的数字比预期小了很多？先扩大列宽再判断。有的命令用 `+` 表示截断，`sprio` 的 TRES 列可能直接截掉尾部数字。例如，`cpu=1562,gres/gpu=1250` 放在 20 个字符的列里，只能看到 `cpu=1562,gres/gpu=12`。

## 方法

只查一份作业时，直接指定列和宽度即可，无需修改系统配置。以下用 `1259` 代表要查的作业号。作业还在排队时，用 `sprio` 看优先级。要核实申请量和实际分配量，用 `sacct` 看 `ReqTRES` 和 `AllocTRES`。

```bash
sprio -j 1259 -o '%i | %r | %T'
sacct -j 1259 --format=JobID%24,ReqTRES%100,AllocTRES%100
```

`sprio` 的 `%T` 显示资源对优先级的贡献，放在最后且不指定固定宽度。`sacct` 的例子将两个资源列分别加宽到 100 个字符。若仍截断，继续加宽对应字段。

| 命令 | 格式示例 | 配套脚本如何设置 |
| --- | --- | --- |
| `sprio` | `-o '%.10i %32r %T'` | `SPRIO_FORMAT` |
| `squeue` | `-o '%.18i %.32P %.28j %.16u %.10T %R'` | `SQUEUE_FORMAT` |
| `sinfo` | `-o '%32P %5a %12l %6D %12t %N'` | `SINFO_FORMAT` |
| `sacct` | `--format=JobID%24,Partition%32,State%24` | `SACCT_FORMAT` |
| `sacctmgr` | `show tres format=Type%16,Name%40,ID%8` | 按查询对象设置 Bash 函数 |
| `sshare` | `--format=Account%32,User%16,FairShare%12` | Bash 函数 |
| `sstat` | `--format=JobID%24,AveCPU%16,MaxRSS%14` | Bash 函数 |
| `sreport` | `cluster utilization format=Cluster%24,Allocated%16` | 按报告类型设置 Bash 函数 |

前三条命令用 `%宽度字段代码`，其余几条用 `字段名%宽度`。`scontrol show job` 等命令默认以键值对显示，`-o` 表示单行输出。脚本不会包装 `sbatch`、`srun`、`salloc` 或 `scancel`。

### 全局默认配置

完整配置保存在 [slurm-output.sh](slurm-output.sh)。需要统一默认列宽时，由超级管理员审阅文件，核对现有配置后安装到 `/etc/profile.d/slurm-output.sh`，属主和组为 `root:root`，权限为 `0644`。只改变 Shell 显示设置，无需重启 Slurm。

如果只想在自己的 Bash 会话试用，可把配套文件保存到个人主目录，检查内容后执行 `source "$HOME/slurm-output.sh"`。

### 加载与使用

系统已安装脚本时，在当前 Bash 会话加载并检查。后续登录通常由 `/etc/profile` 自动加载。

```bash
source /etc/profile.d/slurm-output.sh
type sacctmgr
squeue
sinfo
sacctmgr show tres
```

若非登录交互式 Bash 没有加载系统脚本，可以在个人 `~/.bashrc` 中加入这一行。

```bash
[ ! -r /etc/profile.d/slurm-output.sh ] || . /etc/profile.d/slurm-output.sh
```

只有交互式 Bash 会定义包装函数。`sacctmgr` 和 `sreport` 只匹配脚本列出的完整小写调用，如 `sacctmgr show assoc` 和 `sreport cluster utilization`。缩写、前置选项或交互子命令可能不走默认格式。显式指定格式时，按你给的列显示。

```bash
sacctmgr show assoc format=Cluster%24,Account%24,User%16,GrpTRES%120
sprio -j 1259 -o '%.10i %32r %.12a %.12f %t'
```

第二条用小写字段查看归一化的优先级分量。默认格式固定了字段集合，切换到归一化视图时请显式选择相应字段。

**排除本地显示设置的影响**时，用 `command` 绕过函数。四个格式环境变量会被子进程继承，使用 `env -u` 可以只对本次查询移除对应变量。

```bash
command sacctmgr show tres
command sshare -l
env -u SPRIO_FORMAT sprio -l
env -u SQUEUE_FORMAT squeue -l
env -u SINFO_FORMAT sinfo -N -l
env -u SACCT_FORMAT sacct -j 1259
```

若扩大列宽后数值仍有差异，请把作业号、原始命令和两种输出交给管理员，说明比较的是优先级分量、申请量还是实际分配量。

### 官方参数说明

- 队列和优先级可查 [sprio](https://slurm.schedmd.com/sprio.html)、[squeue](https://slurm.schedmd.com/squeue.html) 和 [sinfo](https://slurm.schedmd.com/sinfo.html)。
- 记账和统计可查 [sacct](https://slurm.schedmd.com/sacct.html)、[sacctmgr](https://slurm.schedmd.com/sacctmgr.html)、[sshare](https://slurm.schedmd.com/sshare.html)、[sstat](https://slurm.schedmd.com/sstat.html) 和 [sreport](https://slurm.schedmd.com/sreport.html)。
