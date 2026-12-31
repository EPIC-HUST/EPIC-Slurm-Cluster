---
layout: default
title: 作业立即失败
parent: 运行实验时出错
grand_parent: 一般用户
nav_order: 2
---

# 作业立即失败

在控制节点按作业号查询状态和退出码。

```bash
sacct -j 12345 --format=JobID%24,State%24,ExitCode,Elapsed,NodeList%40
```

## 从日志里的第一条错误开始

如果控制器还保留作业详情，运行 `scontrol show job 12345`，找 `WorkDir`、`StdOut` 和 `StdErr`。老作业可能已查不到详情，可以回到提交时的脚本或 OOD 会话目录找日志。

| 错误或状态 | 检查和处理 |
| --- | --- |
| `No such file or directory` | 核对脚本的工作目录、解释器、输入文件和日志父目录。Slurm 打开输出文件早于脚本执行，日志目录要在提交前创建。 |
| `Permission denied` | 核对目标节点上输入文件的读取权限、目录访问权限和结果目录的写入权限。涉及共享目录时请联系维护者。 |
| `command not found`、`ModuleNotFoundError` | 在实际运行命令前打印 `command -v python`。核对[conda 初始化与激活命令](../user/05-storage.md#conda)，或用 venv 的 `bin/python` 绝对路径启动。 |
| `TIMEOUT` | 对照耗时和申请的时限，先缩短测试规模或保存检查点，再调整运行时长。 |
| `OUT_OF_MEMORY` 或程序报显存不足 | 前者先查主机内存需求。若日志写的是 `CUDA out of memory`，请查[显存和 GPU 申请](04-gpu-visibility.md)。 |

修改后重新提交。新作业应显示 `COMPLETED` 且退出码为 `0:0`。
