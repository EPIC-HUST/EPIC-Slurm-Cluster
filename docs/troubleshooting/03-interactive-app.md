---
layout: default
title: Interactive App 无法连接
parent: 故障排查
nav_order: 3
---

# Interactive App 无法连接

先回到 OOD 的 **My Interactive Sessions**，在会话卡片上记下应用名、作业号、目标节点和当前状态。浏览器连不上应用时，后台作业可能还在运行，先确认状态再重开。

## 看会话停在哪一步

- **提交时就报错**，核对目标节点、时长和资源上限。GPU 通过表单选择，附加参数里重复填写 `--gres`、`--gpus` 或 `-G` 会被拒绝。
- **还在排队**，目前没有应用进程可连接。按[作业一直排队](01-job-pending.md)查看等待原因。
- **已经运行，但没有连接按钮**，打开会话目录查看启动日志。若报工作目录不存在，请改用目标计算节点上已有且可访问的目录。整个会话目录打不开时，记录路径，转到 [OOD 会话目录不可用](08-ood-session-storage.md)。
- **有按钮但连接失败**，从当前卡片重新打开，避免使用旧会话链接。若日志显示服务已监听且作业仍在运行，请把时间、应用名、节点和浏览器错误状态码交给管理员排查代理连接。
- **会话已结束**，查看[作业退出状态](02-job-failed.md)和会话日志。已退出的服务无法从原卡片重新连接。

请勿转发完整会话链接、令牌、密码或连接配置。
{: .pg-note }

## 只有一款应用在某台节点启动失败

由超级管理员在出错的计算节点核对该应用的启动环境。下面列的是仓库使用的命令或安装位置，检查相应的一项即可。

| 应用 | 检查方法 |
| --- | --- |
| Jupyter | `PATH="/opt/jupyterlab/bin:$PATH" command -v jupyter-lab`，找不到时再核对同一环境中的 `jupyter lab` |
| Code Server | `command -v code-server`，常用位置为 `/usr/local/bin/code-server` |
| Shell（TTYD） | `command -v ttyd`，常用位置为 `/usr/bin/ttyd` |
| TensorBoard | `PATH="/opt/tensorboard/bin:$PATH" command -v tensorboard` |

若日志明确显示缺少运行时，按[手工软件准备](../other/02-manual-software-bootstrap.md)补齐对应应用。用相同节点、相同应用新开一个短会话，确认能进入界面并正常退出。单个应用故障无需下线整个节点。
