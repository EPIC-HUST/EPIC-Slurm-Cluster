---
layout: default
title: 快速开始
parent: 快速入门
nav_order: 1
---

# 快速开始

<img class="peppa-float" src="{{ '/assets/img/peppa-user.png' | relative_url }}" alt="">

这次小实验只用浏览器。你会在 JupyterLab 里计算 1 到 10 的和，看看代码在哪台机器上运行，最后结束作业、释放资源。

开始前，请准备好集群用户名和 Open OnDemand（OOD）独立密码。你还需要至少一台计算节点的 Slurm 作业权限。缺少账号或权限时，请联系管理员开通。

## 1. 打开 OOD

打开 [https://epic-cluster-controller-01:8443/](https://epic-cluster-controller-01:8443/)，输入用户名和 OOD 密码。首次登录如果出现 **Required Reading**，请先阅读提示中的文档并确认。看到 OOD 首页后，跳到[第 2 步](#jupyterlab)。

<a id="hosts"></a>

### 浏览器找不到主机名怎么办？

如果本机的 DNS 无法把 `epic-cluster-controller-01` 解析成 IP 地址，可以先用 [IP 地址打开 OOD](https://222.20.99.125:8443/)。要用上面的主机名访问，请以管理员权限编辑自己电脑上的 hosts 文件。

- Windows 用管理员身份打开记事本，选择「所有文件」，打开 `C:\Windows\System32\drivers\etc\hosts`。
- macOS 或 Linux 在终端运行 `sudo nano /etc/hosts`。

添加下面一行。如果已有同名记录，直接更新那一行。地址有变动时以管理员通知为准。

```text
222.20.99.125 epic-cluster-controller-01
```

保存后重新打开 [OOD](https://epic-cluster-controller-01:8443/)。如果用 IP 访问也超时，请先确认所在网络能访问集群。改 hosts 只能解决主机名解析问题。

<a id="jupyterlab"></a>

## 2. 运行一个交互任务

在 OOD 首页的 **Pinned Apps** 里点 **JupyterLab**，也可以从顶部 **Interactive Apps** 进入。每台计算主机对应一个 Slurm 分区。先选主机，再按下表申请这次小实验的资源。

| 表单字段 | 这次怎么填 |
| --- | --- |
| **Target host** | 从列表里选一台你有权提交作业的主机，记下型号和节点编号。 |
| **CPU cores** | 填 `1`。 |
| **GPU resource** | 手动选 **No GPU**。这几行 Python 用不到显卡。 |
| **Memory (GB)** | 填 `2`。 |
| **Runtime (hours, maximum 32)** | 填 `1`。这是表单允许的最短时限，跑完就可以提前结束。 |
| **Working directory on the target host** | 用目标主机上自己的主目录。若已填好 `/home/你的用户名`，保留即可。 |
| **Account** | 选择管理员分配给你的 Slurm 记账账户。 |
| **Additional sbatch arguments** | 留空。 |

如果 **Target host** 里没有目标主机，回首页看 **Node Status** 的 **Access** 一栏。只有 **SSH** 权限还不能在这台主机上提交作业，请让管理员核对 **Slurm** 授权。

### 连接并运行代码

提交表单后，打开 **My Interactive Sessions**，找到这次 JupyterLab 会话，记下作业号（Job ID）。等状态变为 **Running**，点击 **Connect to Jupyter**。

如果一直在排队，可以先[查看等待原因](../troubleshooting/01-job-pending.md)。如果已在运行却[连不上 JupyterLab](../troubleshooting/03-interactive-app.md)，请检查工作目录是否存在且可写，并按第 3 步取消不用的作业。

在 JupyterLab 里新建一个 Python 笔记本，把下面的代码粘到第一个单元格，按 **Shift + Enter** 运行。

```python
import os
import socket

print("计算节点", socket.gethostname())
print("作业号", os.environ["SLURM_JOB_ID"])
print("1 到 10 的和", sum(range(1, 11)))
```

第一行显示计算节点的主机名，第二行的作业号应与会话中的一致，最后一行的结果是 `55`。

按 **Ctrl + S**（macOS 用 **⌘ + S**）保存笔记本。各计算节点的主目录相互独立，下次想继续编辑，请选同一台主机。

<a id="3-查看任务"></a>

## 3. 结束作业，确认资源释放

<div class="pg-warn">
  <strong>关掉浏览器标签页后，作业还会继续占用资源。</strong> 如果实验已经做完，保存文件后请主动结束作业。结束后，Python 内存里还没保存的结果会丢失。
</div>

1. 回到 OOD 首页，在 **My Jobs** 中按刚才记下的 **ID** 找到这次作业。
2. 点 **Active Jobs**，核对作业号，取消这一个作业并确认。排队中的作业也可以这样取消。
3. 刷新 **Active Jobs**，确认这个作业号已经从活动列表消失。你的其他作业可以继续运行。

也可以打开[控制节点终端](07-cmd-access.md)，运行 `squeue -u "$USER"`。命令正常返回且列表里没有这次的作业号，就说明它已离开队列。若页面显示读取失败，请用这条命令核实。

接下来可以[试跑第一个批处理作业](first-batch.md)，或为自己的实验[选择 GPU](04-shared-resources.md)、[准备数据和运行环境](05-storage.md)、[提交训练脚本](02-jobs.md)。
