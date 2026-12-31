---
layout: default
title: 运行实验时出错
parent: 一般用户
nav_order: 30
has_children: true
has_toc: false
---

# 运行实验时出错

| 我看到的现象 | 现在做什么 |
| --- | --- |
| 提交时被拒绝，没拿到作业号 | 到[首页](dashboard.md)核对该节点是否允许你提交。记下分区名和原始错误，请一般管理员查权限。 |
| 一直没有开始 | [看等待原因](../troubleshooting/01-job-pending.md)，判断是等资源还是需要处理。 |
| 作业在跑，网页却连不上 | [查连接按钮和会话日志](../troubleshooting/03-interactive-app.md)。 |
| 程序找不到 GPU，或看到的数量不对 | [核对申请和实际分配](../troubleshooting/04-gpu-visibility.md)。 |
| 装包、写日志或保存模型失败 | [查写入位置、空间和个人配额](../troubleshooting/05-disk-space.md)。 |
| 很快结束，显示失败或超时 | [查退出码和错误日志](../troubleshooting/02-job-failed.md)。 |
| 显示完成，找不到训练结果 | [查实际运行的命令和结果目录](../troubleshooting/17-job-finishes-immediately.md)。 |
| 命令输出的名字或数字后面多了加号 | [显示完整字段](../troubleshooting/16-slurm-output-format.md)。 |
