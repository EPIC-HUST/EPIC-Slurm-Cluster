---
layout: default
title: 3090 网络、时区与配额排查
parent: 故障排查
grand_parent: 超级管理员
nav_order: 18
---

# 3090 网络、时区与配额排查

以下命令在 `epic-cluster-compute-3090-01` 上执行。2027-01-01 现场处理时，SSH 通过 `eno1` 连接控制节点，`eno2` 没有接线。主机未重启。

## 开机等两分钟才启动 Slurm

```bash
networkctl list
systemctl cat systemd-networkd-wait-online.service
systemd-analyze critical-chain slurmd.service
```

本机 `eno1` 已通过 DHCP 取得地址，`eno2` 仍为 `no-carrier / configuring`。原来的等待命令要求两个接口都就绪，超时后 MUNGE 和 Slurm 才启动。

确认备用口无需参与开机等待后，在 `/etc/netplan/00-installer-config.yaml` 的 `network.ethernets.eno2` 下增加 `optional: true`。保留原来的 `accept-ra: true` 和整个 `eno1` 配置。

```yaml
    eno2:
      optional: true
      accept-ra: true
```

仅这项变更时，重新生成 systemd 等待规则并检查实际命令。远程操作无需执行 `netplan apply` 或重启网络服务。

```bash
sudo systemctl daemon-reload
systemctl show systemd-networkd-wait-online.service -p ExecStart
```

确认等待命令只列出 `eno1` 后，若原单元仍为 `failed`，执行 `sudo systemctl start systemd-networkd-wait-online.service`。本次两条等待命令均在同一秒内成功返回。

## 万兆电口只协商到 1 Gbps

```bash
ip route get 192.168.77.251
sudo ethtool -i eno1
sudo ethtool eno1
systemctl cat epic-3090-link-modes.service
```

对比 `Supported link modes` 和 `Advertised link modes`。3090 的 `ixgbe` 网卡支持 100M、1G、2.5G、5G 和 10G 全双工，但原来只通告 100M、1G 和 10G。若两栏都已包含目标速率，先查交换机端口和线材。

本机沿用 A100 的一次性 systemd 服务方式。`/etc/systemd/system/epic-3090-link-modes.service` 校验网口 MAC 后，只更新上述五档速率位，保留自动协商和其他通告设置。换卡后需重新核对 MAC、驱动和速率位。

**重新协商会短暂断网。** 下方是服务中的配置，远程重试请按下一节先安排回退。

```ini
ExecStart=/usr/sbin/ethtool -s eno1 autoneg on advertise 0x1800000001028/0x1800000001028
```

本次约 6 秒恢复链路、9 秒恢复原 DHCP 地址 `192.168.77.12`，实测 `2500Mb/s Full`。正常运行时无需重复执行。

### 远程重试与回退

仅在确认原通告仍为上述三档、允许短暂断网时使用。先安排节点本机在 90 秒后恢复三档通告。确认定时器为 `active` 后，再重试服务。

```bash
sudo systemd-run --unit=epic-3090-link-rollback --on-active=90s \
  --timer-property=AccuracySec=1s /usr/sbin/ethtool -s eno1 \
  autoneg on advertise 0x1028/0x1800000001028
systemctl is-active epic-3090-link-rollback.timer
```

```bash
sudo systemctl restart epic-3090-link-modes.service
```

从控制节点**新开 SSH 连接**，确认 `ip route get 192.168.77.251` 走 `eno1`，且 `sudo ethtool eno1` 显示预期速率和 `Link detected: yes`，再取消回退。

```bash
sudo systemctl stop epic-3090-link-rollback.timer
```

若无法重连，等待定时器执行后再试。定时器只恢复本次运行的通告。若要撤销开机设置，另执行 `sudo systemctl disable epic-3090-link-modes.service`。单独停止服务不会恢复原速率。

## 日志时间相差 8 小时

用 `timedatectl show -p Timezone -p NTPSynchronized` 区分时区和时钟同步问题。3090 原为 UTC，NTP 已同步。执行 `sudo timedatectl set-timezone Asia/Shanghai` 后与控制节点一致，无需手工调整时钟。

## 配额已开启，但两个 quotaon 单元显示失败

```bash
sudo journalctl -b -u quotaon@home.service -u quotaon@workspace.service
sudo stat /home/aquota.user /workspace/aquota.user
sudo env LC_ALL=C quotaon -pu /home /workspace
sudo repquota -un /home /workspace
```

3090 使用外部配额文件。首次启动时文件尚未创建，后来已完成初始化。仅当两个卷均显示 `is on` 且限额正确时，清除历史失败标记。

```bash
sudo systemctl reset-failed quotaon@home.service quotaon@workspace.service
```

若有卷显示 `is off`，先检查挂载选项和配额文件。`reset-failed` 不会开启配额。不要为了消除历史报错重建配额文件。

## 下次正常开机后复查

```bash
systemctl --failed
systemd-analyze critical-chain slurmd.service
systemctl status epic-3090-link-modes.service --no-pager
sudo ethtool eno1
sudo env LC_ALL=C quotaon -pu /home /workspace
```

确认开机不再等待空闲网口，速率服务为 `active (exited)`，链路为 2.5 Gbps 全双工，两卷均已开启用户配额。
