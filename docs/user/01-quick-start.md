---
layout: default
title: 快速开始
parent: 快速入门
grand_parent: 一般用户
nav_order: 1
---

# 快速开始

<img class="peppa-float" src="{{ '/assets/img/peppa-user.png' | relative_url }}" alt="">

## 1. 打开 OOD

打开 [OOD 门户](https://epic-cluster-controller-01:8443/)，输入用户名和门户密码。首次登录按提示确认 **Required Reading**。进入首页后，点 **Pinned Apps → JupyterLab**。

<a id="jupyterlab"></a>

## 2. 运行一个交互任务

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

提交表单后，打开 **My Interactive Sessions**，找到这次 JupyterLab 会话，记下作业号（Job ID）。等状态变为 **Running**，点击 **Connect to Jupyter**。

在 JupyterLab 里新建一个 Python 笔记本，把下面的代码粘到第一个单元格，按 **Shift + Enter** 运行。

```python
print(sum(range(1, 11)))
```

输出应为 `55`。按 **Ctrl + S** 保存笔记本。

<a id="3-查看任务"></a>

## 3. 结束作业，确认资源释放

在 **Active Jobs** 中取消本次作业。刷新后，该作业号应从活动列表消失。仅关闭标签页会保留作业。

<a id="hosts"></a>

## 用主机名访问门户

可通过 [IP 地址](https://222.20.99.125:8443/) 打开门户。要在本机配置主机名，请编辑 hosts 文件。

- Windows 用管理员身份打开记事本，选择「所有文件」，打开 `C:\Windows\System32\drivers\etc\hosts`。
- macOS 或 Linux 在终端运行 `sudo nano /etc/hosts`。

添加下面一行。如果已有同名记录，直接更新那一行。地址有变动时以管理员通知为准。

```text
222.20.99.125 epic-cluster-controller-01
```

保存后用[主机名](https://epic-cluster-controller-01:8443/)打开门户，页面应显示登录入口或首页。
