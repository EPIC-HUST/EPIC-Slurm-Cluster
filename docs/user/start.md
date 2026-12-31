---
layout: default
title: 快速入门
parent: 一般用户
nav_order: 1
has_children: true
has_toc: false
---

# 快速入门

## 登录集群

请管理员开通 OOD 登录和至少一台计算节点的 Slurm 作业权限。打开 [Open OnDemand（OOD）](https://epic-cluster-controller-01:8443/)，用集群用户名和 OOD 独立密码登录。如果浏览器找不到主机名，请看[如何设置 hosts](01-quick-start.md#hosts)。

## 选一种方式试跑

| 想怎么运行 | 跟着做 | 怎么知道成功了 |
| --- | --- | --- |
| 一边写代码，一边看结果 | [在 JupyterLab 里运行 Python](01-quick-start.md) | 看到作业号、计算节点和结果 `55`，再结束会话。 |
| 一次提交，过会儿回来取结果 | [提交第一个批处理作业](first-batch.md) | 看到同样的计算结果，在作业记录里确认 `COMPLETED`。 |
| 把自己的代码传上去，跑 GPU 训练 | [训练一个小模型并下载结果](first-training.md) | 从日志确认用到了 GPU，取回这次作业的 `metrics.csv`。 |
