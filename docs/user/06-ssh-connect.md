---
layout: default
title: SSH 与 VS Code
parent: 一般用户
nav_order: 12
---

<a id="通过ssh访问"></a>

# SSH 与 VS Code

## SSH 访问计算节点

以下示例通过控制节点连接已开通 SSH 的 RTX4070-01。

### 1. 保存登录密钥

在自己的 OOD 文件管理器中进入控制节点主目录下的 `.ssh`，如有需要先显示隐藏文件。只在自己的可信设备上下载 `epic_cluster_ed25519`，保存到下面的位置。带 `.pub` 后缀的是公钥，不能用来替代私钥。

- macOS 或 Linux 保存在 `~/.ssh/epic_cluster_ed25519`，执行 `chmod 600 ~/.ssh/epic_cluster_ed25519`。
- Windows 保存在 `%USERPROFILE%\.ssh\epic_cluster_ed25519`，通过文件属性的「安全」选项确认只有自己的账户能读取。注意文件名不要多出 `.txt`。

### 2. 配置本机连接

打开本机 `~/.ssh/config`，Windows 对应 `%USERPROFILE%\.ssh\config`。把下例的 `visitor` 换成自己的用户名，目标主机换成已获授权的完整主机名。下面用 `epic-work` 作为该节点的本机别名。

```sshconfig
Host epic-controller
    HostName epic-cluster-controller-01
    User visitor
    IdentityFile ~/.ssh/epic_cluster_ed25519
    IdentitiesOnly yes

Host epic-work
    HostName epic-cluster-compute-rtx4070-01
    User visitor
    IdentityFile ~/.ssh/epic_cluster_ed25519
    IdentitiesOnly yes
    ProxyJump epic-controller
```

首次连接按管理员提供的指纹确认主机身份。在本机执行以下命令，应返回 `epic-cluster-compute-rtx4070-01`。

```bash
ssh epic-work hostname
```

<a id="transfer"></a>

## 在本机和计算节点之间传文件

本例把配置上传到 RTX4070-01 的个人主目录，再取回该节点 `~/epic-fit/metrics.csv` 中已有的结果。请按实际位置修改文件名。若按[第一次 GPU 训练](first-training.md#download)操作，结果在共享目录中，可直接从网页下载。

```bash
scp ./config.yaml epic-work:config.yaml
scp epic-work:epic-fit/metrics.csv ./metrics.csv
```

同步整个项目可以用 `rsync -av ./project/ epic-work:project/`。

## 在本地 VS Code 连接计算节点

1. 在本机安装 **Remote - SSH** 扩展。
2. 用命令面板运行 **Remote-SSH: Connect to Host...**，选择 `epic-work`。
3. 打开项目目录，左下角应显示 **SSH: epic-work**。
