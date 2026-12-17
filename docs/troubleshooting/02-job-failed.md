---
layout: default
title: 作业立即失败
parent: 故障排查
nav_order: 2
---

# 作业立即失败

先把提交时被拒和启动后失败分开。还没拿到作业号就收到报错，请保留原文，按[作业或分区异常](07-job-partition.md)核对提交参数。已经有作业号时，在[控制节点终端](../user/07-cmd-access.md)查记录。把 `12345` 换成你的作业号。

```bash
sacct -j 12345 --format=JobID%24,State%24,ExitCode,Elapsed,NodeList%40
```

看主作业及 `.batch`、各作业步的结果。`ExitCode` 中冒号前是退出码，后面是信号编号。主作业显示 `COMPLETED` 但没有结果，请转到[作业瞬间完成](17-job-finishes-immediately.md)。

## 从日志里的第一条错误开始

如果控制器还保留作业详情，运行 `scontrol show job 12345`，找 `WorkDir`、`StdOut` 和 `StdErr`。老作业可能已查不到详情，可以回到提交时的脚本或 OOD 会话目录找日志。

| 错误或状态 | 检查和处理 |
| --- | --- |
| `No such file or directory` | 核对脚本的工作目录、解释器、输入文件和日志父目录。Slurm 打开输出文件早于脚本执行，日志目录要在提交前创建。 |
| `Permission denied` | 核对目标节点上输入文件的读取权限、目录访问权限和结果目录的写入权限。涉及共享目录时请联系维护者。 |
| `command not found`、`ModuleNotFoundError` | 在脚本里显式加载环境，在实际运行命令前打印 `command -v python`，核对解释器。 |
| `TIMEOUT` | 对照耗时和申请的时限，先缩短测试规模或保存检查点，再调整运行时长。 |
| `OUT_OF_MEMORY` 或程序报显存不足 | 前者先查主机内存需求。若日志写的是 `CUDA out of memory`，请查[显存和 GPU 申请](04-gpu-visibility.md)。 |

计算节点和控制节点的 `/home` 各自独立，`/workspace` 也属于本机。确认文件在**作业实际运行的节点**，规划中的 `/data` 尚不可用。小脚本和配置可放到 [OOD 项目目录](../user/project-manager.md#create)，大型数据放目标节点的 `/workspace`。

修正后先用少量输入验证。若多次在同一节点、同一步失败，请把作业号、节点、退出码和第一条相关错误发给管理员。
