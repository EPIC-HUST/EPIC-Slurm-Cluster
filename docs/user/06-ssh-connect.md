---
layout: default
title: SSH 与 VS Code
parent: 用户指南
nav_order: 11
---

<a id="通过ssh访问"></a>

# SSH 与 VS Code

想从自己的电脑打开计算节点上的项目，可以让 SSH 先连控制节点，再转到目标主机。这个转发步骤叫 **ProxyJump**。本地 VS Code、`scp` 和其他读取 SSH 配置的工具都能复用同一个别名。

## SSH 访问计算节点

### 1. 确认 SSH 权限

在 [OOD 首页](dashboard.md)的 **Node Status → Access** 确认目标主机有 **SSH** 标记。只有 **Slurm** 的用户可以用网页里的 [Code Server 或 Shell](interactive-apps.md)。需要 Remote Files 或本地 SSH 时，请联系管理员开通对应主机的 SSH 权限。

计算节点位于集群内网。先确认自己的电脑能解析 `epic-cluster-controller-01`，如果只能通过 IP 访问网页，按[主机名设置](01-quick-start.md#hosts)处理。

### 2. 把控制节点私钥复制到本地设备

集群在控制节点上给你生成了一对密钥。打开[控制节点终端](07-cmd-access.md)，用下面的命令查看**公钥指纹**，稍后可以核对本机拿到的密钥。

```bash
ssh-keygen -lf ~/.ssh/epic_cluster_ed25519.pub
```

在自己的 OOD 文件管理器中进入控制节点主目录下的 `.ssh`，如有需要先显示隐藏文件。只在自己的可信设备上下载 `epic_cluster_ed25519`，保存到下面的位置。带 `.pub` 后缀的是公钥，不能用来替代私钥。

- macOS 或 Linux 保存在 `~/.ssh/epic_cluster_ed25519`，执行 `chmod 600 ~/.ssh/epic_cluster_ed25519`。
- Windows 保存在 `%USERPROFILE%\.ssh\epic_cluster_ed25519`，通过文件属性的「安全」选项确认只有自己的账户能读取。注意文件名不要多出 `.txt`。

在本机终端执行 `ssh-keygen -lf ~/.ssh/epic_cluster_ed25519`。Windows PowerShell 可用 `ssh-keygen -lf "$env:USERPROFILE\.ssh\epic_cluster_ed25519"`。核对两边的指纹是否一致。

**不要把私钥粘贴到聊天、邮件或工单中。** 若本机已有同名密钥，先核对指纹，不要直接覆盖。私钥一旦泄露，立即联系管理员撤销并重新授权。
{: .pg-warn }

### 3. 配置本地 SSH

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

在本机终端逐条测试。首次连接请与管理员核对提示中的主机指纹。第一条应返回控制节点名，第二条应返回计算节点名。若第一条就失败，先检查控制节点地址和本机私钥。只有第二条失败时，检查目标主机名和 SSH 授权。

```bash
ssh epic-controller hostname
ssh epic-work hostname
```

还要连接另一台主机时，复制 `Host epic-work` 这一段，换一个别名和对应的 `HostName` 即可。旧配置中的自定义别名也可以继续使用。

<a id="transfer"></a>

## 在本机和计算节点之间传文件

从本机当前目录上传一份配置到计算节点的主目录。第二条演示从计算节点取回一份已经存在的结果文件，执行前换成实际路径。

```bash
scp ./config.yaml epic-work:config.yaml
scp epic-work:/workspace/runs/EPIC-RL/visitor/demo/metrics.csv ./metrics.csv
```

同步整个项目可以用 `rsync -av ./project/ epic-work:/workspace/runs/EPIC-RL/visitor/project/`。先确认两端都装有 `rsync`，并把目标路径改为自己有权限写入的目录。

## 在本地 VS Code 连接计算节点

1. 在本机安装 **Remote - SSH** 扩展，先确认 `ssh epic-work hostname` 能返回正确节点名。
2. 用命令面板运行 **Remote-SSH: Connect to Host...**，选择 `epic-work`。
3. 在远程窗口里打开项目目录。在集成终端用 `hostname` 和 `pwd` 核对主机与目录。

SSH 适合编辑代码和传文件。登录本身不会分配 GPU，训练请从[控制节点提交脚本](scripts.md#sbatch)，或启动已分配 GPU 的[交互应用](interactive-apps.md)。
