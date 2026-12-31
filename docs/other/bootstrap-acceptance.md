---
layout: default
title: 配额、开放与验收
parent: 部署指南
grand_parent: 超级管理员
nav_order: 6
---

# 配额、开放与验收

装机时做[第 1 节](#quota)。完成[监控部署](bootstrap-monitoring.md)后，从第 2 节继续。

<a id="quota"></a>

## 1. 启用 ext4 用户配额

| 主机与实际挂载点 | 软限额 | 硬限额 | 宽限期 |
| --- | ---: | ---: | ---: |
| 控制节点 `/`，含本机 Home | 5 GiB | 无 | 3 天 |
| A100 `/home` | 20 GiB | 30 GiB | 3 天 |
| A100 `/workspace` | 512 GiB | 无 | 7 天 |

在 `/etc/fstab` 对应挂载项的第四列追加 `usrquota`。用 `lsblk -f` 查看文件系统 UUID，将下方的 `卷UUID` 换成对应的值。

仅在救援环境对**未挂载的新 ext4 文件系统**逐个执行。文件系统检查通过后再开启配额。

```bash
sudo e2fsck -f /dev/disk/by-uuid/卷UUID &&
  sudo tune2fs -O quota -Q usrquota /dev/disk/by-uuid/卷UUID
sudo tune2fs -l /dev/disk/by-uuid/卷UUID | grep quota
```

输出应包含 `quota` 特性和用户配额 inode。重启回正常系统后，继续[配置内网](bootstrap-network.md)。

<a id="quota-check"></a>

### 确认配额已开启

安装 `quota` 后，在对应机器查询配额状态。各挂载点应显示 `user quota ... is on`。

```bash
# 控制节点
sudo quotaon -p /
```

```bash
# A100
sudo quotaon -p /home /workspace
```

## 2. 准备 A100 的工作目录和登录限制

在已挂载 `/workspace` 的 A100 上建立各组目录和公共缓存目录。

```bash
sudo install -d /workspace/{envs,data,runs,temp}
sudo install -d -g EPIC-RL -m 3770 /workspace/{envs,data,runs,temp}/EPIC-RL
sudo install -d -g CGCL -m 3770 /workspace/{envs,data,runs,temp}/CGCL
sudo install -d -g MLLMs -m 3770 /workspace/{envs,data,runs,temp}/MLLMs
sudo install -d -g CV3D -m 3770 /workspace/{envs,data,runs,temp}/CV3D
sudo install -d -g nue -m 3770 /workspace/{envs,data,runs,temp}/nue
sudo install -d -m 1777 /workspace/.pip-cache /workspace/.conda-cache
```

<a id="ssh-gpu"></a>

### 限制 SSH 会话使用 GPU

在受控计算节点创建配置文件。

```bash
sudo install -d /etc/systemd/system/user.slice.d
sudoedit /etc/systemd/system/user.slice.d/no-gpu.conf
```

写入以下内容并保存。

```ini
[Slice]
DevicePolicy=closed
DeviceAllow=char-pts rw
DeviceAllow=/dev/ptmx rw
DeviceAllow=/dev/tty rw
DeviceAllow=/dev/fuse rw
DeviceAllow=/dev/nvidiactl rw
DeviceAllow=/dev/nvidia-uvm rw
```

执行 `sudo reboot` 重启计算节点。普通账号通过 SSH 登录后，执行 `nvidia-smi -L` 应无法使用物理 GPU。

<a id="first-apply"></a>

## 3. 发布限额，建立正式基线

在控制节点用[首批清单](bootstrap-ansible.md#first)发布配额。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
sudo ansible-playbook playbooks/disk_quotas.yml -e @/root/epic-first/first.yml
```

在控制节点和 A100 分别运行 `sudo quota -s -u smoketest`，限额应与第 1 节一致。

在控制节点执行首次全量部署。

```bash
sudo /usr/bin/python3 -I ../tools/epic_user.py plan --full
sudo /usr/bin/python3 -I ../tools/epic_user.py check --full
sudo /usr/bin/python3 -I ../tools/epic_user.py apply --full
sudo /usr/bin/python3 -I ../tools/epic_user.py plan
```

最后一次 `plan` 应不再列出本次变更。

## 4. 交给具名管理员

在控制节点发布管理员名单，`opslead` 应加入 `epic-superadmins`。

```bash
sudo ansible-playbook playbooks/administrators.yml
id opslead
```

按提示设置 `opslead` 的系统和门户密码，以及 `smoketest` 的门户密码。

```bash
sudo passwd opslead
sudo htpasswd -B -C 10 /etc/ood/auth/htpasswd opslead
sudo epic-user ood-passwd smoketest
```

## 5. 开放分区

在控制节点发布正式配置。同名分区应显示 `State=UP`。

```bash
sudo ansible-playbook playbooks/slurm.yml
scontrol -o show partition
```

## 6. 提交 GPU 作业

用 `smoketest` 向第一台 RTX4070 申请一张 GPU。

```bash
sudo -u smoketest srun -p epic-cluster-compute-rtx4070-01 --chdir=/tmp --time=00:02:00 \
  --gres=gpu:1 nvidia-smi -L
```

输出应列出分配的 GPU。

## 7. 登录门户

用 `opslead` 登录 [OOD](../user/01-quick-start.md#1-打开-ood)，打开 **User Management**。用户目录应列出首批账户。验收专用的 `smoketest` 可按[停用流程](../admin/index.md#停用和恢复)收回权限。
