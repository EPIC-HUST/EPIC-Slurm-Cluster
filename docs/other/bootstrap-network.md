---
layout: default
title: 控制节点网关与内网
parent: 部署指南
grand_parent: 超级管理员
nav_order: 1
---

# 控制节点网关与内网

以下示例适用于新建网关，控制节点只有本集群一项转发任务。将 `enp1s0` 和 `enp2s0` 分别换成校园网口和集群网口。

## 1. 接线

控制节点一口接校园网，另一口接企业路由器 **LAN**。计算节点接其余 LAN 口或下游交换机。路由器 WAN 口留空。

## 2. 给控制节点配置两个网口

在控制节点控制台编辑 `/etc/netplan/60-epic.yaml`。校园网口使用 DHCP，内网口只配置静态地址。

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
sudo netplan try --timeout 120
ip -br -4 addr
ip -4 route show default
```

应用后内网口应显示 `192.168.77.251/24`，默认路由走校园网口。按校园网要求完成认证。

## 3. 在控制节点启用 IPv4 转发和 NAT

在控制节点执行 `sudo apt-get install nftables`，将以下规则写入 `/etc/epic-gateway.nft`。

```text
create table ip epic_gateway
add chain ip epic_gateway forward { type filter hook forward priority filter; policy drop; }
add rule ip epic_gateway forward iifname "enp2s0" oifname "enp1s0" ip saddr 192.168.77.0/24 ct state new,established,related counter accept
add rule ip epic_gateway forward iifname "enp1s0" oifname "enp2s0" ip daddr 192.168.77.0/24 ct state established,related counter accept
add chain ip epic_gateway postrouting { type nat hook postrouting priority srcnat; policy accept; }
add rule ip epic_gateway postrouting oifname "enp1s0" ip saddr 192.168.77.0/24 counter masquerade
```

将以下单元写入 `/etc/systemd/system/epic-gateway.service`。该服务负责加载规则和开启转发。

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

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now epic-gateway.service
sysctl net.ipv4.ip_forward
sudo nft list table ip epic_gateway
```

`ip_forward` 应为 `1`，`epic_gateway` 表应包含上面的转发和地址转换规则。

## 4. 下发租约，核实节点地址

在企业路由器的 LAN 页面设置 DHCP，按各业务口 MAC 绑定固定租约。

| 设置项 | 值 |
| --- | --- |
| LAN 管理地址与掩码 | `192.168.77.1`、`255.255.255.0` |
| DHCP 默认网关（选项 3） | `192.168.77.251` |
| DNS（选项 6） | `8.8.8.8`、`114.114.114.114` |
| 临时地址池 | `192.168.77.200` 至 `192.168.77.229` |
| 正式服务器保留地址 | 按[地址分配表](../developer/11-network-address-plan.md#地址分配)、实际租约和资产记录核对，排除已占用地址 |

计算节点使用 DHCP。将以下配置写入集群网口的 Netplan 文件，`eno1` 换成实际接口名。

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    eno1:
      dhcp4: true
      dhcp-identifier: mac
```

```bash
sudo netplan apply
ip -br -4 addr
ip -4 route show default
```

地址应与固定租约一致，默认网关为 `192.168.77.251`。

<a id="gateway-test"></a>

## 5. 确认计算节点能访问外网

在计算节点请求外部软件源，收到 HTTP 响应头即表示连通。

```bash
curl -4IsS --noproxy '*' --max-time 10 https://download.docker.com/
```

继续[部署 Ansible](bootstrap-ansible.md)。

## 停用网关

在控制节点执行下列命令，转发值应恢复为 `0`。

```bash
sudo systemctl disable --now epic-gateway.service
sysctl net.ipv4.ip_forward
```
