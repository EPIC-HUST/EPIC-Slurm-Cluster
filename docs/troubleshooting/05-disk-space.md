---
layout: default
title: 磁盘空间不足
parent: 运行实验时出错
grand_parent: 一般用户
nav_order: 5
---

# 磁盘空间不足

在出现写入错误的主机上，按报错选择命令。示例路径为 `$HOME`。

| 报错 | 命令 | 处理 |
| --- | --- | --- |
| `Disk quota exceeded` | `quota -s` | 将个人用量降到限额以下 |
| `No space left on device` | `df -h "$HOME"` | 迁移文件，释放该分区空间 |
| 分区还有空间却无法创建文件 | `df -i "$HOME"` | 若 inode 已耗尽，清理可再生成的小文件 |

A100 的 `/home` 和 `/workspace` 分别计配额。可按[缓存设置](../user/05-storage.md#设置-pip-和-conda-缓存)调整缓存位置。处理后重试原写入操作。
