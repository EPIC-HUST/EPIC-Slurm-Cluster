---
layout: default
title: 配额、开放与验收
parent: 部署指南
grand_parent: 附录
nav_order: 6
---

# 配额、开放与验收

装机时先做第 1 节的离线准备。完成[监控部署](bootstrap-monitoring.md)后回到这里，核对配额和 GPU 隔离，再生成正式用户基线。整个验收期间只允许维护人员和验收账号接入。

<a id="quota"></a>

## 1. 启用 ext4 用户配额

先在已安装的系统中确认挂载点和文件系统 UUID。只对下表三项启用用户配额。RTX 4070 节点当前没有 `disk_quotas` 声明。

| 主机与实际挂载点 | 软限额 | 硬限额 | 宽限期 |
| --- | ---: | ---: | ---: |
| 控制节点 `/`，含本机 Home | 5 GiB | 无 | 3 天 |
| A100 `/home` | 20 GiB | 30 GiB | 3 天 |
| A100 `/workspace` | 512 GiB | 无 | 7 天 |

```bash
findmnt -t ext4 -o TARGET,SOURCE,UUID,OPTIONS
lsblk -f
sudo cp -an /etc/fstab /root/fstab.before-quota
```

以下是为**新装 ext4** 选择的[内置配额方式](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/managing_file_systems/limiting-storage-space-usage-on-ext4-with-quotas_managing-file-systems)。先核对备份。已有配额、旧版外部配额文件或其他文件系统时，先按原方式检查，跳过下方修改。不要在运行中的根分区、已挂载分区、RAID 成员盘或物理卷上执行离线命令。
{: .pg-danger }

在正常系统中用 `sudoedit /etc/fstab` 给表中实际挂载项的第四列追加 `usrquota`，例如把 `defaults` 改为 `defaults,usrquota`，其余选项、UUID 和列均保留。用 `sudo findmnt --verify` 校验。然后从安装介质进入救援环境，确认卷组或 RAID 已正常组装，目标文件系统未被自动挂载。逐个输入上一步的**文件系统 UUID**。

```bash
read -rp 'Filesystem UUID: ' uuid
dev="/dev/disk/by-uuid/${uuid:?}"
lsblk -o NAME,SIZE,FSTYPE,UUID,MOUNTPOINTS "$dev"
sudo tune2fs -l "$dev" | grep -E 'Filesystem features|quota inode'
```

核对目标是未挂载的新 ext4，且尚无 `quota` 特性后再执行以下命令。`e2fsck` 若报告错误或需要修复，先停下确认原因。不要强制继续。

```bash
sudo e2fsck -f "$dev" &&
  sudo tune2fs -O quota -Q usrquota "$dev"
sudo tune2fs -l "$dev" | grep -E 'Filesystem features|quota inode'
```

预期特性中出现 `quota`，并有用户配额 inode。重启回正常系统，安装 `quota` 工具后按主机检查。若刚完成装机，现在可以返回[第一章](bootstrap-network.md)，在[第二章](bootstrap-ansible.md)安装工具后再查。

```bash
# 控制节点
sudo env LC_ALL=C quotaon -p /
sudo repquota -u -n -p -v /
```

```bash
# A100
for fs in /home /workspace; do
  findmnt -M "$fs"
  sudo env LC_ALL=C quotaon -p "$fs"
  sudo repquota -u -n -p -v "$fs"
done
```

每个挂载点都要有 `user quota on … is on`。未开启时检查启动日志、挂载参数和配额 inode，确认已有内部记账后可用 `sudo quotaon -u /workspace` 对相应挂载点启用执行限制，再验证重启后仍然有效。控制节点的 `/home` 只是目录，向它单独设置限额会失败。若 fstab 修改造成启动失败，从救援环境挂载系统根卷，将卷内 `root/fstab.before-quota` 还原到该卷的 `etc/fstab` 后重新检查。

## 2. 准备 A100 的工作目录和登录限制

在 A100 检查 `findmnt -M /workspace` 指向数据阵列。下面是[用户存储约定](../user/05-storage.md)对应的一种建目录方式，仅用于空目录。项目组目录设置组继承和粘滞位，个人子目录由本人创建。共享缓存父目录也启用粘滞位。

```bash
if mountpoint -q /workspace; then
  for area in envs data runs temp; do
    sudo install -d -m 0755 "/workspace/$area"
    for group in EPIC-RL CGCL MLLMs CV3D nue; do
      sudo install -d -o root -g "$group" -m 3770 "/workspace/$area/$group"
    done
  done
  sudo install -d -m 1777 /workspace/.pip-cache /workspace/.conda-cache
fi
```

**仅在 A100** 限制普通登录会话的设备访问。先检查 `systemctl cat user.slice`、`ls -l /dev/nvidia*` 和 `stat -fc %T /sys/fs/cgroup`。下例适用于 cgroup v2，最后一条应显示 `cgroup2fs`。原机的 drop-in 未纳入仓库，有可信备份时按[节点基线](../developer/09-a100-node-baseline.md)审阅恢复。以下按 [systemd 设备规则](https://www.man7.org/linux/man-pages/man5/systemd.resource-control.5.html)重建最小示例，需现场验证 SSH、PTY 和作业隔离。

先从带外控制台执行 `sudo install -d /etc/systemd/system/user.slice.d`，用 `sudoedit /etc/systemd/system/user.slice.d/no-gpu.conf` 新建以下文件。不要放行物理 GPU、整类 NVIDIA 设备或 DRM render 节点，也不要给普通账号授予系统 Docker 权限。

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

执行 `sudo systemctl daemon-reload`，在维护窗口重启 A100。保留控制台，确认可新开 SSH 会话。若无法登录，在控制台将**本次新增**的文件移至 `/root/`，重新加载并重启恢复，分区继续保持关闭。不要在远程会话中直接重启 `user.slice`。

```bash
systemctl show user.slice -p DevicePolicy -p DeviceAllow
systemctl is-active slurmd nvidia-dcgm-exporter
sudo systemd-run --pty --slice=system.slice nvidia-smi -L
```

管理员维护路径应能看到八张卡。在控制节点执行 `sudo -iu opslead ssh -t epic-cluster-compute-a100-01`，在该登录会话检查 `cat /proc/self/cgroup` 和 `nvidia-smi -L`。应在 `user.slice` 下，不能使用物理 GPU。若能直接计算，先查会话归属、其他 drop-in 和容器权限。Slurm 作业内的设备另外在第 5 节验收。

## 3. 发布限额，建立正式基线

回到**控制节点**的 `/srv/epic/repos/EPIC-Slurm-Cluster/ansible`，沿用[第二章的两个函数](bootstrap-ansible.md#first)。确认冻结清单和当前版本一致，`cmp` 应安静退出且退出码为 0。若有差别，先核对谁改了哪些身份与授权，重新审核所有受影响的步骤。

```bash
sudo cmp /root/epic-first/users-frozen.yml /srv/epic/registry/registry.yml
epic_first playbooks/disk_quotas.yml --check
epic_first playbooks/disk_quotas.yml
```

在**控制节点和 A100** 分别运行以下检查。采集器以本机文件系统为准，经共享会话目录报告。若采集失败，检查 NFS 实际挂载以及 `administrator` 的 UID/GID，勿关闭 `root_squash`。

```bash
sudo quota -s -u smoketest
systemctl is-active epic-disk-quota-collector.timer
sudo systemctl start epic-disk-quota-collector.service
sudo journalctl -u epic-disk-quota-collector.service -n 15 --no-pager
```

在**控制节点**按顺序执行。每次确认上一条成功，计划里没有非预期用户或延后主机，所有主机 `failed=0`、`unreachable=0`，才执行正式应用。

```bash
sudo /usr/bin/python3 -I ../tools/epic_user.py validate
sudo /usr/bin/python3 -I ../tools/epic_user.py plan --full
sudo /usr/bin/python3 -I ../tools/epic_user.py check --full
sudo /usr/bin/python3 -I ../tools/epic_user.py apply --full
```

`user_onboarding.yml` 会重新核对身份、公钥、Slurm 关联、配额和门户用户文件。若失败，保留 `inflight.yml`，从失败主机的第一条错误开始排查，然后重新检查并应用。不要手工复制清单冒充基线。

```bash
sudo ls -l /srv/epic/registry/{registry.yml,applied.yml,snapshots/1.yml}
sudo /usr/bin/python3 -I ../tools/epic_user.py plan
sudo systemctl start epic-ood-nodes.service
sudo stat "/run/epic-ood-nodes/$(id -u smoketest).json"
unset -f epic_first
```

`snapshots/1.yml` 对应示例第一版。预期没有未部署事项。**从这里开始只用 `epic_playbook`**，单独执行剧本时默认读取正式基线。

## 4. 交给具名管理员

在控制节点安装管理员组、sudoers、`epic-user`、到期定时器和用户管理应用。核对 Linux 组和 Slurm 管理级别两处结果。

```bash
epic_playbook playbooks/administrators.yml --syntax-check
epic_playbook playbooks/administrators.yml
sudo visudo -c
id opslead
sudo -l -U opslead
sudo -l -U smoketest
sudo sacctmgr show user format=User,AdminLevel
systemctl is-active epic-user-expire.timer
```

`opslead` 应属于 `epic-superadmins` 且为 Slurm Administrator。`smoketest` 不应有 sudo 授权或 Slurm 管理级别。保留初装会话，核实接收人身份后由本人在受控终端设置两个独立密码。Linux 密码供 sudo 使用，门户密码仅用于 OOD。普通账号用受限命令设置门户密码。已有密码文件绝不能对 [htpasswd](https://httpd.apache.org/docs/2.4/programs/htpasswd.html) 使用 `-c`，否则会覆盖其他人的记录。

```bash
sudo passwd opslead
sudo htpasswd -B -C 10 /etc/ood/auth/htpasswd opslead
sudo /usr/local/sbin/epic-user ood-passwd smoketest
sudo stat -c '%U:%G %a' /etc/ood/auth/htpasswd
```

密码文件应为 `root:www-data 640`。若用外部 SSH 管理控制节点，在 `/home/opslead/.ssh/authorized_keys` 的受管标记块**外**追加已核对指纹的个人公钥，保留原文件所有者和 600 权限。由超管开一个全新的登录会话，验证 `sudo -v`、`sudo epic-user plan` 和网页管理入口。核对普通账号看不到管理入口且直接访问也被拒绝。

## 5. 开放分区，验证一项真实作业

确认三个节点都已注册，门户与外部网络仍限制在验收范围。先看差异，此时预期从 `INACTIVE` 切换到站点配置的 `UP`。若还有其他变化先停下核对。正式命令不再传临时分区状态。

```bash
epic_playbook playbooks/slurm.yml --check --diff
epic_playbook playbooks/slurm.yml
scontrol -o show partition
sinfo -N -o '%N %P %t %G'
sinfo -R
```

若仍显示 `INACTIVE`，检查控制节点的 `/etc/slurm/slurm.conf` 和 `sudo scontrol reconfigure` 的结果。`DOWN` 或 `DRAIN` 按[节点状态](../troubleshooting/12-node-state.md)定位原因，不要批量强制恢复。以下命令在控制节点执行，先确保有空闲 GPU。

```bash
p=epic-cluster-compute-rtx4070-01
sudo -Hu smoketest srun -p "$p" --chdir=/tmp --time=00:02:00 \
  --gres=gpu:1 bash -c 'echo "$SLURM_JOB_ID"; hostname; nvidia-smi -L'
sudo -iu opslead srun -p epic-cluster-compute-a100-01 --chdir=/tmp \
  --time=00:02:00 --gres=gpu:1 nvidia-smi -L
```

第一条应输出作业号、第一台 4070 的主机名和所获设备。第二条应能访问分配的单卡。用下面的命令查询第一条作业的记账记录，等待作业结束并确认 `COMPLETED`、`ExitCode=0:0` 和 Account 正确。

```bash
read -rp 'Job ID: ' job
sudo sacct -j "$job" -o JobID,User,Account,Partition,AllocTRES,State,ExitCode
```

再验证两种拒绝，防止权限误放。第一条尝试用集群密钥直连获准提交的节点，预期拒绝公钥。第二条向未授权的分区试投，预期因 Account 与分区关联不匹配被拒。若提示主机指纹错误、连接超时或分区关闭，不能算权限验证通过。

```bash
sudo -iu smoketest ssh -o BatchMode=yes -o IdentitiesOnly=yes \
  -o StrictHostKeyChecking=accept-new -i /home/smoketest/.ssh/epic_cluster_ed25519 \
  epic-cluster-compute-rtx4070-01 true
sudo -iu smoketest sbatch --test-only -p epic-cluster-compute-rtx4070-02 \
  --chdir=/tmp --time=00:01:00 --wrap=hostname
```

若权限异常，先停止开放。新站点可用 `epic_playbook playbooks/slurm.yml -e slurm_partition_state=INACTIVE` 恢复关闭状态并复核。另查 `squeue`，该操作不会清退已运行的作业，也不会撤销 SSH 和门户会话。
{: .pg-warn }

## 6. 从浏览器走完最后一遍

1. 用 `smoketest` 登录已验证证书的门户，核对首页仅显示获授权的第一台 4070，远程文件列表不应出现未授权主机。查看控制节点磁盘报告和更新时间。
2. 在第一台 4070 启动一个短时 JupyterLab 会话，打开终端执行 `hostname`，在首页核对作业号，再主动结束会话。确认 `squeue -u smoketest` 中不再有该作业。若排队成功却连不上，先查[会话目录](../troubleshooting/08-ood-session-storage.md)、代理目标和节点运行时。
3. 用 `opslead` 查看 A100 的两项配额、远程文件、用户管理和 Grafana。检查作业时间附近的指标、时间戳和采集目标。门户可见与实际授权分别验收。
4. 若 `smoketest` 仅用于验收，退出会话后执行 `sudo epic-user disable smoketest`，核对 `sudo epic-user plan` 和 `sudo epic-user check`，确认没有夹带变更后执行 `sudo epic-user apply`。再确认无法重新登录和提交作业。

**交接前**保存版本清单、网卡与租约表、配置差异、最近一次通过的作业号和验证时间。将控制节点清单全目录、凭据、数据库备份、Slurm 状态、网关和设备限制文件存到独立受控介质，验证可以恢复。会话共享目录与 RAID0 都不承担备份职责。确认具名超管可独立登录后，再按站点规定保管初装账号和部署密钥。

日常维护转到[服务巡检](../developer/05-operations.md)、[超级管理员操作](../developer/06-superadmin.md)和[用户管理](../admin/users.md)。
