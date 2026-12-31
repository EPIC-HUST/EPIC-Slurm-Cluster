---
layout: default
title: 配额、开放与验收
parent: 首次部署集群
grand_parent: 超级管理员
nav_order: 6
---

# 配额、开放与验收

<a id="2-准备-a100-的工作目录和登录限制"></a>

<a id="ssh-gpu"></a>

## 1. 限制 A100 的 SSH 会话使用 GPU

{% include deploy/gpu-login.md %}

<a id="first-apply"></a>

## 2. 发布限额，建立正式基线

在控制节点用首批用户清单发布配额。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
sudo ansible-playbook playbooks/disk_quotas.yml -e @/root/epic-first/first.yml
```

在控制节点和 A100 分别运行 `sudo quota -s -u smoketest`，核对装机时约定的限额。

在控制节点执行首次全量部署。

```bash
sudo /usr/bin/python3 -I ../tools/epic_user.py plan --full
sudo /usr/bin/python3 -I ../tools/epic_user.py check --full
sudo /usr/bin/python3 -I ../tools/epic_user.py apply --full
sudo /usr/bin/python3 -I ../tools/epic_user.py plan
```

最后一次 `plan` 应不再列出本次变更。

## 3. 交给具名管理员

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

## 4. 开放分区

在控制节点发布正式配置。同名分区应显示 `State=UP`。

```bash
sudo ansible-playbook playbooks/slurm.yml
scontrol -o show partition
```

## 5. 提交 GPU 作业

用 `smoketest` 向第一台 RTX4070 申请一张 GPU。

```bash
sudo -u smoketest srun -p epic-cluster-compute-rtx4070-01 --chdir=/tmp --time=00:02:00 \
  --gres=gpu:1 nvidia-smi -L
```

输出应列出分配的 GPU。

## 6. 登录门户

用 `opslead` 登录 [OOD](https://epic-cluster-controller-01:8443/)，打开 **User Management**。用户目录应列出首批账户。验收专用的 `smoketest` 可按[停用流程](../admin/index.md#停用和恢复)收回权限。
