---
layout: default
title: 控制节点网关与内网
parent: 部署指南
grand_parent: 附录
nav_order: 1
---

# 控制节点网关与内网

先让控制节点自己能上网，再接通内网，最后让一台计算节点经控制节点访问软件源。计算节点从企业路由器 `192.168.77.1` 领取地址，出网时却把包发给控制节点 `192.168.77.251`。**把 DHCP 的网关填成路由器自己的地址，计算节点就只能通内网。**

仓库保留了[实际拓扑、地址规划和连通性记录](../developer/11-network-address-plan.md)，没有保留当时逐条执行的命令、网卡名或完整防火墙文件。以下是按该拓扑重建的一套做法，适用于全新安装的 Ubuntu Server 24.04、[Netplan](https://netplan.readthedocs.io/en/stable/examples/) 和 systemd-networkd。文中的接口名、规则表和服务名均为示例。已有网关可参考第 1、5 节的只读检查，按现场名称查询，跳过启用服务的步骤。

## 1. 确认接线和管理入口

控制节点 `epic-cluster-controller-01` 一口接校园网，另一口接企业路由器 **LAN**。计算节点接其他 LAN 口或同一广播域的二层交换机。路由器 WAN 口留空。先只接一台测试机，确认该网段只有企业路由器提供 DHCP。

在控制节点本地控制台或带外管理终端操作。保留现有 SSH 会话，另开终端测试新连接。替换旧网关时先备份路由器配置，记下原网关、租约和接线。新旧网关不得同时在同一网段使用 `.251`。
{: .pg-warn }

在**控制节点**运行以下命令。按机箱端口、MAC 和实际接线辨认两块网卡。若通过 SSH 登录，确认到管理端的回程使用哪块网卡。

```bash
ip -br link
ip -br -4 addr
ip -4 route
networkctl list
sudo netplan get
if [ -n "${SSH_CONNECTION:-}" ]; then ip route get "${SSH_CONNECTION%% *}"; fi
sysctl net.ipv4.ip_forward
systemctl is-active ufw firewalld nftables docker libvirtd
systemctl is-enabled ufw firewalld nftables docker libvirtd
if command -v nft >/dev/null; then sudo nft list ruleset; fi
if command -v iptables-save >/dev/null; then sudo iptables-save; fi
if command -v iptables-legacy-save >/dev/null; then sudo iptables-legacy-save; fi
```

下文以 `enp1s0` 为校园网口、`enp2s0` 为集群网口。**同时替换 Netplan 和 nftables 示例里的接口名**。控制节点和测试机分别在自己的 Bash 终端备份配置。记下各自的备份路径，重新登录后需重新设置 `backup`。

```bash
backup=$(sudo mktemp -d /root/epic-network.XXXXXXXX)
echo "$backup"
sudo cp -a /etc/netplan /etc/hosts "${backup:?}/"
```

## 2. 给控制节点配置两个网口

在控制节点确认 `192.168.77.0/24` 不与校园网或其他路由重叠。安装系统时如果已经用 DHCP 接通校园网，保留该接口及认证配置，只添加集群网口。先用 `sudo ls -l /etc/netplan` 找到现有文件。一个接口只保留一份定义，注意按 MAC 匹配的配置。若文件由 cloud-init 等工具生成，先确认重启后配置从哪里生成。

两块网卡都未配置时，用 `sudoedit /etc/netplan/60-epic.yaml` 新建以下文件。已有校园网配置时，删除示例中的 `enp1s0` 段后再保存。集群口只配置直连地址，不设网关和 DNS。校园网口从 DHCP 获取地址，按学校规定完成认证。不要把 OOD 里登记的入口地址硬写进网卡。

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
    enp2s0:
      dhcp4: false
      dhcp6: false
      accept-ra: false
      addresses: [192.168.77.251/24]
```

```bash
sudo chmod 600 /etc/netplan/60-epic.yaml
sudo netplan generate && sudo netplan try --timeout 120
```

在倒计时结束前从另一终端检查以下结果，并尝试重新登录。确认只有校园网口提供 IPv4 默认路由，集群口有 `192.168.77.251/24`，再回到原终端按回车。若管理连接中断，等超时后在控制台同时检查磁盘文件和实际路由。[Netplan 的试用模式](https://netplan.readthedocs.io/en/stable/netplan-try/)可能未完全回退。

```bash
ip -br -4 addr
ip -4 route show default
ip -4 route get 8.8.8.8
ip -4 route get 192.168.77.1
```

校园网认证后先确认控制节点本身能解析域名并访问 HTTPS。若失败，先修复上游连接。

```bash
resolvectl query download.docker.com
curl -4IsS --noproxy '*' --max-time 10 https://download.docker.com/
sudo apt-get update && sudo apt-get install nftables
```

## 3. 在控制节点启用 IPv4 转发和 NAT

下列配置只适用于**没有其他转发任务、原先 IPv4 转发关闭**的新机。它会丢弃未明确放行的所有 IPv4 转发包。控制节点本机 SSH、OOD 等服务的入站访问仍由主机防火墙管理。
{: .pg-warn }

```bash
sudo nft list ruleset
if command -v ufw >/dev/null; then sudo ufw status verbose; fi
sysctl net.ipv4.ip_forward
sudo grep -RHnE 'ip_forward|\.forwarding' /etc/sysctl.conf /etc/sysctl.d /usr/lib/sysctl.d
systemctl is-enabled nftables.service
systemctl cat epic-gateway.service
sudo ls -l /etc/epic-gateway.nft
```

确认 `ip_forward = 0`，没有其他开机配置会打开转发，示例服务和文件尚不存在。最后两条此时应报告找不到目标。UFW 是否启用以 `ufw status` 为准。已有转发链、NAT、容器网桥、VPN 或正在管理规则的防火墙服务时，先在现有配置中合并下述两个方向的放行条件和源 NAT。不要并行启用本页服务，不要清空规则集或重启会清空规则的服务。

用 `sudoedit /etc/epic-gateway.nft` 写入下列规则。第一条放行来自集群网段、经校园网口出站的连接。反方向只放行已建立连接的回包及相关流量。最后一条用[出接口当前地址替换源地址](https://netfilter.org/projects/nftables/manpage.html)，校园网 DHCP 换址后新连接仍可使用新地址。

```text
create table ip epic_gateway
add chain ip epic_gateway forward { type filter hook forward priority filter; policy drop; }
add rule ip epic_gateway forward iifname "enp2s0" oifname "enp1s0" ip saddr 192.168.77.0/24 ct state new,established,related counter accept
add rule ip epic_gateway forward iifname "enp1s0" oifname "enp2s0" ip daddr 192.168.77.0/24 ct state established,related counter accept
add chain ip epic_gateway postrouting { type nat hook postrouting priority srcnat; policy accept; }
add rule ip epic_gateway postrouting oifname "enp1s0" ip saddr 192.168.77.0/24 counter masquerade
```

先只检查语法。若有报错或同名表已存在，停止并查清原因。

```bash
sudo nft -c -f /etc/epic-gateway.nft
```

用 `sudoedit /etc/systemd/system/epic-gateway.service` 新建以下单元。[systemd 按顺序执行启动命令](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)，规则加载失败时不会执行开启转发的命令。停用时先关转发，再移除本表。这里由同一个单元管理两步，无需另写 `ip_forward=1` 到 sysctl 配置，也无需启用发行版的 `nftables.service`。

```ini
[Unit]
Description=EPIC IPv4 gateway
After=systemd-sysctl.service network.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/sbin/nft -f /etc/epic-gateway.nft
ExecStart=/usr/sbin/sysctl -w net.ipv4.ip_forward=1
ExecStop=/usr/sbin/sysctl -w net.ipv4.ip_forward=0
ExecStop=/usr/sbin/nft delete table ip epic_gateway

[Install]
WantedBy=multi-user.target
```

[Linux 内核文档](https://docs.kernel.org/networking/ip-sysctl.html)说明切换 `ip_forward` 会重置相关 IPv4 参数。若有自定义网络加固配置，先核对切换影响。先试运行，验收后再设为开机启动。

```bash
sudo systemd-analyze verify /etc/systemd/system/epic-gateway.service &&
  sudo systemctl daemon-reload &&
  sudo systemctl start epic-gateway.service
systemctl status epic-gateway.service --no-pager
sysctl net.ipv4.ip_forward
sudo nft list table ip epic_gateway
```

预期服务为 `active (exited)`，转发值为 `1`，两条转发规则和一条 masquerade 规则可见。启动失败时先查 `sudo journalctl -b -u epic-gateway.service`，按第 6 节处理残留表。

## 4. 下发租约，配置节点名解析

在企业路由器管理界面设置 LAN 和 DHCP。更改管理地址后，从同一网段重新连接。确认路由器支持自定义网关和动态池外的固定租约。

| 设置项 | 值 |
| --- | --- |
| LAN 管理地址与掩码 | `192.168.77.1`、`255.255.255.0` |
| DHCP 默认网关（选项 3） | `192.168.77.251` |
| DNS（选项 6） | `8.8.8.8`、`114.114.114.114` |
| 临时地址池 | `192.168.77.200` 至 `192.168.77.229` |
| 正式服务器保留地址 | 按[地址分配表](../developer/11-network-address-plan.md#地址分配)、实际租约和资产记录核对，排除已占用地址 |

在**测试机**上用 `ip -br link` 读取接入 LAN 的网卡 MAC。在路由器中将该 MAC、`ansible/inventory/hosts.yml` 里的稳定主机名和核准的 IP 绑定。RTX 4070 二号机的 `.50`、`.51` 记录有冲突，核实前两者都不要分配。

测试机只接内网，保留 DHCP 客户端。若从未配置网卡，按第 2 节方法新建文件、校验和试用，只写以下内容。将 `eno1` 换成测试机实际接口。已启用 DHCP 时，等租约更新或从本机控制台执行 `sudo networkctl renew eno1`。路由器仍返回旧租约时，在维护窗口从控制台重新连接网卡。

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    eno1:
      dhcp4: true
      dhcp-identifier: mac
```

公共 DNS 无法提供集群内部名称。已有内部解析时先用 `getent ahostsv4` 检查结果。没有内部解析时，在**控制节点和各计算节点**用 `sudoedit /etc/hosts` 维护同一组内网记录。以下第二行仅在实际租约确认为 `.11` 时使用，其他主机逐台按租约补齐。保留 localhost 条目，清理同一集群名称指向回环、旧地址或校园网地址的冲突记录。

```text
192.168.77.251 epic-cluster-controller-01
192.168.77.11  epic-cluster-compute-rtx4070-01
```

## 5. 验收并启用开机启动

先在**测试机**检查地址和路由，再发起一个新的 HTTPS 连接。

```bash
ip -br -4 addr
ip -4 route show default
ip -4 route get 8.8.8.8
resolvectl status eno1
getent ahostsv4 epic-cluster-controller-01
ping -c 3 192.168.77.251
resolvectl query download.docker.com
curl -4IsS --noproxy '*' --max-time 10 https://download.docker.com/
```

地址应为核准租约，前缀为 `/24`。唯一默认路由和到公网的下一跳均为 `192.168.77.251`，控制节点名也应解析到这个地址。核对 DNS 列表和 HTTPS 响应，单独一次 ICMP 超时不能判定断网。

在**控制节点**检查测试机名和转发计数。将 `node` 换成本次验收的主机。

```bash
node=epic-cluster-compute-rtx4070-01
getent ahostsv4 "$node"
sudo nft list table ip epic_gateway
```

重复测试机上的 HTTPS 请求，对比两次计数。两个转发方向都应增加，NAT 只在新连接建立时计数。出站不增加时先查客户端网关、接口名和源网段。出站增加但回包为零时检查 masquerade、校园网认证和上游连通性。公网正常、节点名错误时查内部解析。

验收通过后在**控制节点**执行以下命令。在维护窗口重启控制节点后重新核对校园网认证、管理登录、路由、服务、转发值和规则，再从测试机重复本节检查。

```bash
sudo systemctl enable epic-gateway.service
systemctl is-enabled epic-gateway.service
```

再逐台接入其余计算节点，重复租约、名称解析和出网检查。全部通过后继续[配置 Ansible 与首批用户](bootstrap-ansible.md)。下面的回退步骤只在需要撤销时使用。

## 6. 回退本次配置

若替换原有网关，先安排切回原设备，恢复企业路由器原有 DHCP 选项和绑定，让测试机更新租约。相同地址的网关先断开新机集群口再接回旧机。若只是转发验证失败，保留可用的管理连接和内网配置，只撤销第 3 节。

```bash
sudo systemctl disable --now epic-gateway.service
sysctl net.ipv4.ip_forward
sudo nft list tables
```

预期转发恢复为 `0`，`ip epic_gateway` 表消失。若启动中途失败，systemd 可能没有执行停止命令。仅在确认原值为 `0`、表为本次创建且仍残留时手动执行以下两步。

```bash
sudo sysctl -w net.ipv4.ip_forward=0 &&
  sudo nft delete table ip epic_gateway
```

要撤销网卡或解析改动，在相应机器的控制台核对第 1 节记下的备份。下面假定 `60-epic.yaml` 为本次新建、`/etc/hosts` 期间没有其他修改。只执行对应行。若改的是原有文件，从备份恢复该文件并保留其他人的后续改动。

```bash
sudo mv /etc/netplan/60-epic.yaml "${backup:?}/60-epic.yaml.withdrawn"
sudo cp -a "${backup:?}/hosts" /etc/hosts
sudo netplan generate && sudo netplan try --timeout 120
```

重新核对管理端回程路由、SSH 新连接和原有内网访问。确认恢复后再关闭控制台。
