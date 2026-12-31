---
layout: default
title: 网络与静态地址规划
parent: 系统运维
nav_order: 7
---

# 网络与静态地址规划

需要把 NAT 交给控制节点时，按[控制节点网关与内网](../other/bootstrap-network.md)配置双网口、转发、地址转换和 DHCP，再从计算节点验证出口。

接入机器前，先选对地址段，再查真实租约。控制节点作为内部网关，企业路由器负责给服务器分配地址。正式计算节点保留 DHCP 客户端配置，稳定 IP 由路由器根据网卡 MAC 下发。

**给新服务器选地址时，先分清两个网口。** 业务口给 Ubuntu、SSH 和集群服务使用，BMC 是独立的远程管理口。两者的 MAC 和 IP 分开登记。分配前先查路由器的固定绑定和实际租约。
{: .pg-warn }

## 当前拓扑

下图适用于接入集群内网的主机。各机实际接线和网卡管理方式见[各节点维护状态](12-node-maintenance.md)。

```text
校园网
  │
  ├── 校园网口 wan0（静态 IPv4）
  │
epic-cluster-controller-01
  ├── 校园网口：校园网地址和系统唯一默认路由
  └── 集群网口：192.168.77.251/24
          │
          └── 企业路由器 LAN 交换平面
                  ├── 管理地址：192.168.77.1/24
                  ├── DHCP、固定租约、网关和 DNS 下发
                  ├── LAN 口直连计算节点
                  └── LAN 口连接二层交换机后扩展计算节点
```

企业路由器只使用 LAN 交换平面，WAN 口不接线，也不负责互联网出口 NAT。路由器 LAN、下游二层交换机和内部主机位于同一个二层广播域。计算节点可以直接接 LAN 口，也可以经过二层交换机接入。

## 网络约定

| 参数 | 约定 |
| --- | --- |
| 集群 IPv4 子网 | `192.168.77.0/24` |
| 计算节点默认网关 | 控制节点集群网口 `192.168.77.251` |
| DHCP 服务 | 企业路由器，管理口为 `192.168.77.1` |
| VLAN DNS | `8.8.8.8`、`114.114.114.114` |
| 控制节点校园网入口 | OOD 配置当前声明 `222.20.99.125`，独立于内网固定租约。 |

控制节点只在校园网口设置默认路由。迁入内网后的计算节点只走集群网关，不配校园网地址或第二条默认路由。主机名解析要另行验证，能解析公共域名并不代表能解析内部节点名。

## 外网数据路径

```text
计算节点
  → 默认网关 192.168.77.251
  → 控制节点 IPv4 forwarding
  → nftables masquerade
  → 控制节点校园网口
  → 校园网和互联网
```

控制节点允许内网主动发起连接及其返回流量，不把校园网入站连接转发给计算节点。2026 年 9 月 2 日的自由节点测试记录显示，外网首跳为 `192.168.77.251`，第二跳进入校园网，公网 IP、DNS 和 HTTPS 均可用。变更后请按[现场验证](#verify-network)复测。

## 地址分配

### 1. 网络设备 `192.168.77.0-9`

| 地址 | 用途 |
| --- | --- |
| `192.168.77.0` | 网络地址，不分配。 |
| `192.168.77.1` | 企业路由器管理地址。 |
| `192.168.77.2` | 无线路由器管理地址。 |
| `192.168.77.3–9` | 留给网络设备，按现场登记核对。 |

交换机出厂管理地址曾记录为 `192.168.1.253`。当前管理地址未知，旧地址不属于集群子网，部署和日常通信不能依赖它。

### 2. `192.168.77.10-49` 受控节点

| 地址 | 记录和处理方式 |
| --- | --- |
| `192.168.77.10` | `epic-cluster-compute-a100-01` 已接入内网，地址由 `cluster_hosts` 写入各受管主机的解析表。 |
| `192.168.77.11` | `epic-cluster-compute-rtx4070-01` 已接入内网并纳入解析表。该机属于 `free_compute_nodes`，用于测试。 |
| `192.168.77.12` | [`epic-cluster-compute-3090-01`](nodes/rtx3090-01.md) 业务网口。 |
| `192.168.77.13–49` | 受控节点规划范围，分配前查租约和资产记录。 |

### 3. `192.168.77.50-99` BMC 带外管理

| 地址 | 记录和处理方式 |
| --- | --- |
| `192.168.77.50` | `epic-cluster-compute-a100-01` BMC |
| `192.168.77.51` | `epic-cluster-compute-3090-01` BMC |
| `192.168.77.52–99` | BMC 预留地址。 |

### 4. `192.168.77.100-199` 自由节点

<a id="rtx4070-02"></a>

| 地址 | 记录和处理方式 |
| --- | --- |
| `192.168.77.100` | `B365-M-AORUS-ELITE` 的规划记录，使用前核对实际租约。 |
| `192.168.77.101` | 地址表为 `epic-cluster-compute-rtx4070-02` 预留，不能据此认定机器已经切换。 |
| `192.168.77.102–199` | 自由节点规划范围，分配前查租约和资产记录。 |

二号机仍走校园网 DHCP。`.101` 是预留地址。旧记录中的 `.50`、`.51` 已划入 BMC 管理段，不再用于计算节点业务网卡。

控制节点查不到二号机时，按[二号机维护记录](nodes/rtx4070-02.md)核对现场地址和解析。

### 5. `192.168.77.200-229` 临时 DHCP 地址池

临时设备由 DHCP 动态分配。正式服务器的固定租约从对应的服务器地址段选择。

### 6. `192.168.77.230-255` 预留

| 地址 | 用途 |
| --- | --- |
| `192.168.77.240` | 开发者主机 O16 的分配记录。 |
| `192.168.77.251` | `epic-cluster-controller-01` 集群网口和内部默认网关。 |
| `192.168.77.255` | 广播地址，不分配。 |

该段其余地址保留。调整范围或启用预留地址前，先记录拟议用途，再修改设备和相关配置。

## 分配规则

1. 确认机器用途和接线位置，核对实际接入的网卡。稳定主机名用于 inventory、分区、SSH 和授权，换 IP 时保留主机名。
2. 比对路由器固定绑定和动态租约、资产记录、inventory、内部解析和目标广播域内的已知设备。关机的主机也可能占有固定地址，不能只凭 ping 无响应判断可用。
3. 在路由器里绑定主机名、地址与 MAC。保留服务器的 DHCP 客户端设置。若是远程换址，先确认可用的备用管理方式，避免续租时失去连接。
4. 等客户端更新租约，或在维护窗口重新连接网络。在新机上用 `ip -4 -br address` 查地址，用 `ip -br link` 核对网卡 MAC。新机拿到固定地址后，回到[新增计算节点教程](07-add-node-checklist.md)登记主机。已有节点换址时，继续下一节。

<a id="cluster-hosts"></a>

## 用 Ansible 维护内网主机名

在 `ansible/inventory/group_vars/all/network.yml` 的 `cluster_network_hosts` 中，每行对应一台已登记的内网机器。修改时保留已有条目，只增加或更新目标主机。校园网用户访问 OOD 仍按[登录说明](../user/01-quick-start.md#hosts)使用校园网地址。

```yaml
cluster_network_hosts:
  epic-cluster-controller-01: 192.168.77.251
  epic-cluster-compute-a100-01: 192.168.77.10
  epic-cluster-compute-rtx4070-01: 192.168.77.11
```

先把主机加入 inventory 的 `controllers` 或 `compute_nodes` 组，再把稳定主机名和已核实的地址填入映射。地址必须在 `192.168.77.0/24` 内且互不重复。RTX 4070 二号机尚未纳入映射，运行时会跳过。

`--limit` 只选要写入的机器，每台仍会收到完整映射。剧本不修改网卡、DHCP 或 `ansible_host`，也不重启服务。`site.yml` 不包含这个剧本。

### 先让控制节点能按名称连接

由超级管理员在**控制节点**[核对部署版本](../other/01-lab-deployment.md#deploy-revision)，再按[执行命令前](06-superadmin.md#执行命令前)进入 `ansible/` 并定义 `epic_playbook`。控制节点使用本地连接，即使刚清理过 `/etc/hosts`，也能独立执行第一步。

```bash
epic_playbook playbooks/cluster_hosts.yml --limit controllers --check --diff
```

核对差异。角色移除旧记录中指向回环、校园网或其他地址的受管名称，保留同一行的其他别名、`localhost` 和无关记录，统一生成 `ANSIBLE MANAGED EPIC CLUSTER HOSTS` 区块。区块内只放角色生成的内容。实际写入前会备份原文件。

```bash
epic_playbook playbooks/cluster_hosts.yml --limit controllers
getent ahostsv4 epic-cluster-compute-a100-01
getent ahostsv4 epic-cluster-compute-rtx4070-01
```

每个名字都应只返回对应的内网 IPv4。若仍无法解析，先核对部署版本、映射和 `/etc/nsswitch.conf` 的 `hosts:` 项。首次接入时，在此处完成[维护账号 SSH 和提权验证](../other/bootstrap-ansible.md#node-ssh)，核实主机指纹。

### 再同步计算节点

在控制节点预览变更。下例只选了 A100 和 4070 一号机。新增或换址时，根据 `network.yml` 列出全部已登记的内网计算节点，包括这次新增的机器。

```bash
nodes=epic-cluster-compute-a100-01,epic-cluster-compute-rtx4070-01
epic_playbook playbooks/cluster_hosts.yml --limit "$nodes" --check --diff
```

确认目标和差异后应用。只有正式运行才会在写入后用 `getent ahostsv4` 校验每个名字。再预演一次，未发生其他改动时应为 `changed=0`。

```bash
epic_playbook playbooks/cluster_hosts.yml --limit "$nodes"
epic_playbook playbooks/cluster_hosts.yml --limit "controllers,$nodes" --check --diff
```

### 验收与回退

在**每台受管机器**上查询全部名字和地址，包含本机。逐项对照 `network.yml`。正向查询应返回内网地址，反向查询应返回同一主机名。下面以三台机器为例，每台都应得到三组一致的结果。

```bash
getent hosts epic-cluster-controller-01 epic-cluster-compute-a100-01 epic-cluster-compute-rtx4070-01
getent hosts 192.168.77.251 192.168.77.10 192.168.77.11
```

**解析正确后，另查仍在运行的服务。** 迁移过地址的节点可能继续签发带旧地址的 MUNGE 凭据，已挂载的 OOD 共享目录也可能仍连接旧地址。在装有相应服务的节点上只读检查。
{: .pg-note }

```bash
munge -n | unmunge | grep -E 'STATUS|ENCODE_HOST'
findmnt -rn -t nfs,nfs4 -M /srv/epic/ood -o SOURCE,OPTIONS
```

核对 `ENCODE_HOST` 中的本机地址和挂载选项里的服务端 `addr=192.168.77.251`。自动挂载空闲时可能没有 NFS 记录。若仍指向旧地址，先查作业和 [OOD 共享目录](10-shared-storage.md#ood)的使用情况，在维护窗口另行处理。

若某台验证失败，先暂停后续部署，检查该机实际文件。修正映射后重新预览并发布。若失去按名称连接的能力，从控制台核对该机 `/etc/hosts.*~` 的时间和内容，比较差异后恢复本次变更前的记录，保留其他人的后续修改。移出映射的机器会被跳过，退役前需单独处理其本地记录。

<a id="verify-network"></a>

## 现场验证

在**新机**上检查活动网卡地址、前缀、默认路由、DNS 和内部解析。

```bash
hostnamectl
ip -br link
ip -4 address
ip route
ip route get 8.8.8.8
resolvectl status
getent hosts epic-cluster-controller-01
resolvectl query download.docker.com
curl -IsS --max-time 10 https://download.docker.com/
```

确认网卡 MAC 与绑定一致，地址使用 `/24` 前缀，外网路由经过 `192.168.77.251`。若地址错误，先对照 DHCP 绑定和租约时间。只有 DNS 异常时检查下发的解析器。若内网正常、所有计算节点都无法访问外网，再查网关。

在**控制节点**上将示例换成目标主机，检查主机名解析、出接口和网关转发配置。

```bash
node=epic-cluster-compute-a100-01
getent ahostsv4 "$node"
ip route
sysctl net.ipv4.ip_forward
sudo nft list ruleset
```

确认主机名解析到已验收地址，默认路由走校园网，IPv4 转发已启用，内网出站流量匹配预期的 masquerade 规则。若结果不符，先核对变更记录，不要清空防火墙或添加第二条默认路由。连接验证通过后，再按[新增计算节点](07-add-node-checklist.md)检查 Ansible、监控和 OOD 导出。
