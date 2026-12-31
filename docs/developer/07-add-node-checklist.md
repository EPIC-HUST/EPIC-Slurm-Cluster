---
layout: default
title: 新增计算节点
parent: 系统运维
nav_order: 3
---

<a id="新增节点-checklist"></a>

# 新增计算节点

把一台 GPU 服务器接入已有集群时，先让控制器认识它，再让测试用户提交作业。等资源、存储和网页应用都验收通过，才给其他人授权。请超级管理员在变更记录里写明主机名、负责人、维护窗口和计划开放时间。

## 1. 变更准备

- [ ] 按 `epic-cluster-compute-<型号>-<序号>` 选定稳定主机名。同名分区会被授权清单和作业脚本引用，换 IP 时保留名称。
- [ ] 记录 CPU、内存、GPU 型号与数量、本地盘、管理地址、网卡 MAC 和 BMC 维护方式。确认谁负责保存凭据。
- [ ] 确认控制器、SlurmDBD 和 `epic` 记账记录正常。运行 `sudo epic-user plan`，处理未完成的部署，避免测试授权与无关用户修改一起发布。
- [ ] 确定测试账户、允许使用的 Account 和回退方式。保留原配置与发布版本，先不要给普通用户新增该节点的访问权。

## 2. 主机和运行时

按[网络规划](11-network-address-plan.md)绑定固定租约，核实实际 IP、维护账号和 SSH 指纹。先准备第 3 节的主机和内网地址声明，按[内网主机名维护](11-network-address-plan.md#cluster-hosts)发布解析，再按[计算节点环境安装](08-compute-node-environment.md)准备软件。完成后逐项核对。

- [ ] 在控制节点和新节点上用 `getent hosts` 查询对方主机名，确认地址和路由正确。检查时间同步、管理员 SSH、主机密钥和提权。
- [ ] 核对 `slurmd -C`、`slurmd -V` 和 `nvidia-smi -L`。确认 MUNGE 使用集群密钥，两端能解码对方生成的凭证。检查日志目录和 spool 的属主、权限及可用空间。
- [ ] 确认本地 `/home` 和需要的 `/workspace` 已正确挂载，需启用的配额已初始化。`/srv/epic/ood` 由 OOD 剧本挂载，不在挂载点里放本地文件。计划中的 [`/data`](10-shared-storage.md)不作为上线条件。
- [ ] 核对 GPU 驱动、容器运行时、DCGM 镜像 digest、node_exporter、nvitop-exporter 和四个 OOD 应用入口。记录实际版本。受控节点还要核对[普通 SSH 登录的设备限制](09-a100-node-baseline.md#ssh-登录会话与-gpu)。

## 3. 仓库声明

在同一次审核中同步以下文件。路径相对于 `ansible/`。

| 文件 | 填写和检查 |
| --- | --- |
| `inventory/hosts.yml` | 受控节点加入 `controlled_compute_nodes`，自由节点加入 `free_compute_nodes`。GPU 监控还需加入 `gpu_nodes`。 |
| `inventory/group_vars/all/network.yml` | 在 `cluster_network_hosts` 中按 inventory 名登记已核实的内网地址。先在控制节点应用，再同步新机和其他已纳管计算节点。 |
| `inventory/host_vars/<节点名>.yml` | 按实测填写 CPU 拓扑、扣除系统预留后的内存、GPU 数量、每卡 shard 数、分区选择策略、`slurm_oversubscribe`、计费权重、OOD 显示名及适用的配额。首次接入显式设置 `slurm_partition_state: INACTIVE`。 |
| `vars/slurm_partitions.yml` | 每台主机对应一个同名分区，`host` 指向稳定主机名，`management_class` 与分组一致。 |
| `vars/slurm_accounts.yml`、`vars/slurm_qos.yml` | 只有新增 Account 或调整 QoS 才修改，先核对已有账户和调度策略。 |

**为什么要显式关闭分区？** `slurm.conf.j2` 根据 inventory 生成分区，缺省状态为 `UP`。新节点在控制器登记前还不能按节点名执行 `DRAIN`。先让分区保持 [`INACTIVE`](https://slurm.schedmd.com/scontrol.html)，待注册和权限核对完成后再开放测试。
{: .pg-note }

`gpu_nodes` 只决定 GPU 监控范围。当前 Slurm 模板还会为所有计算节点渲染 GPU 和 shard，验收也会检查 GPU 数。接入纯 CPU 节点前，先审阅模板和校验任务，不能只从该组移除主机。

## 4. 分阶段部署

在控制节点按[超级管理员操作](06-superadmin.md#执行命令前)进入部署目录并定义 `epic_playbook`。以下用尚未分配的示例名 `epic-cluster-compute-rtx4070-03`，请换成经审核的新节点。先确认 inventory 连接和提权。

```bash
node=epic-cluster-compute-rtx4070-03
sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible "$node" -m ping
sudo epic-user validate
```

每一步先运行表中的检查命令，审阅目标和变更，再去掉 `--check` 运行同一条命令。可对不含敏感信息的模板加 `--diff`。一个阶段通过后再做下一步。直接运行的用户相关剧本读取 `applied.yml`。

| 顺序 | 检查命令 | 正式运行后确认 |
| --- | --- | --- |
| 1 | `epic_playbook playbooks/users.yml --limit "$node" --check` | 新节点上有正确的 Linux 用户、私有组和 UID/GID。若冲突，先[核对身份](../troubleshooting/14-identity-conflict.md)。 |
| 2 | `epic_playbook playbooks/ssh_access.yml --limit "controllers,$node" --check` | 控制节点作为密钥来源参与运行。若[预检缺少用户](../troubleshooting/15-ssh-preflight.md)，回到上一步。 |
| 3 | `epic_playbook playbooks/slurm_associations.yml --check` | 复核集群范围的账户、QoS 和分区关联。新增节点通常无需重新配置 MariaDB。 |
| 4 | `epic_playbook playbooks/slurm.yml --check` | 共享配置发布到控制节点和全部计算节点。控制器重读配置后，新节点正常注册且分区仍关闭。 |
| 5 | `epic_playbook playbooks/monitoring.yml --check` | 检查 Prometheus 目标和 exporter。若需改 Grafana 配置，先单独检查和发布 `grafana.yml`。 |
| 6 | `epic_playbook playbooks/ood.yml --check` | 控制节点更新 NFS 导出，计算节点通过运行时检查并启用自动挂载，最后发布应用和菜单。变更前确认对已有会话的影响。 |
| 7 | `epic_playbook playbooks/disk_quotas.yml --limit "$node" --check` | 仅在声明了 `disk_quotas` 时执行，核对限额、宽限期和采集任务。 |

Slurm 剧本会按配置变更触发 `scontrol reconfigure` 或重启计算节点的 `slurmd`，并检查所有节点注册。若核对结果异常，先查日志和[节点状态](../troubleshooting/12-node-state.md)。保持新分区关闭，避免反复重启整套服务。

## 5. 验收

在控制节点核实资源。`Gres` 要同时反映实卡数和 shard 总数。确认没有 `INVALID_REG`、`DOWN` 或未解释的 `DRAIN`。

```bash
sinfo -N -l
scontrol show node "$node"
scontrol show partition "$node"
sudo sacctmgr show association where Cluster=epic Partition="$node" format=User,Account,Partition
```

只给测试账号增加新节点授权。下面的命令会替换该账号在这台机器上的全部权限，如还要测试 SSH，请改为 `"$node=ssh,slurm"`。修改前记下原授权，测试后恢复。

```bash
sudo epic-user show exampleuser
sudo epic-user edit exampleuser --access "$node=slurm"
sudo epic-user plan
sudo epic-user check
```

核对计划后运行 `sudo epic-user apply --revision <已检查的版本号>`。再次检查 Association、其他可提交用户和队列。确认只有预期的测试范围后，把新节点 host vars 中的 `slurm_partition_state` 改成 `UP`，审核并重新执行上面的 Slurm 步骤。若另有维护标记，确认原因已解除后再按[节点维护流程](05-operations.md#slurm-和节点)恢复。

在**测试账号的控制节点终端**重新设置 `node`，从共享的 OOD 目录启动短作业。先核对目录存在，再执行。

```bash
node=epic-cluster-compute-rtx4070-03
work="/srv/epic/ood/users/$USER/ondemand/data/sys"
srun -p "$node" -t 00:05:00 --chdir="$work" bash -c 'hostname && pwd && test -w .'
srun -p "$node" -t 00:05:00 --chdir="$work" --gres=gpu:1 \
  bash -c 'echo "$CUDA_VISIBLE_DEVICES" && nvidia-smi -L'
```

- [ ] CPU 作业返回预期的主机和工作目录，GPU 作业只看到申请到的设备。按[共享 GPU 示例](../user/04-shared-resources.md)检查输出文件和 `AllocTRES`。
- [ ] 在计算节点核实 `munge`、`slurmd`、`node_exporter`、`nvitop-exporter` 和 `nvidia-dcgm-exporter` 正常。Prometheus 和 Grafana 有该节点的新数据。
- [ ] 在 OOD 用测试账户实际启动一个需要的交互应用，确认目标主机、调度、反向代理和关闭会话都可用。未授权用户看不到该节点的提交选项。

## 6. 回退与交接

**验收失败时**，已登记的节点先用 `scontrol update NodeName="$node" State=DRAIN Reason="acceptance failed"` 暂停接单。保留失败作业号和日志，核对已有任务后再维护。若决定撤回节点，先在主机和分区声明仍有效时撤销测试授权并部署，核对清单、重试和延后记录，再撤回新增配置。直接删 inventory 会使引用该主机的清单无法通过校验。
{: .pg-warn }

重新运行受影响的最小剧本，核对旧节点、分区和关联未受影响。保留 SlurmDBD 历史数据。若验收成功，恢复测试账号原权限，按[用户管理](../admin/users.md)正式分配 SSH 与 Slurm 授权，再通知管理员可用的分区、资源和限制。

验收后更新[各节点维护状态](12-node-maintenance.md)，写明实测版本、软件来源、网络管理方式、本机保留项和待验证事项。交接记录另存关键命令、作业号、异常处理、开放时间、设备负责人和 BMC 凭据保管位置。不要在变更记录中贴密钥或密码。
