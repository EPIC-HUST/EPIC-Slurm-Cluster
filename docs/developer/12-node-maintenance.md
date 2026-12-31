---
layout: default
title: 各节点维护状态
parent: 系统运维
nav_order: 0
---

# 各节点维护状态

**核对日期：2026-12-31。** 交接时先按主机名找到对应机器，再查配置由谁管理、哪些改动还没验证。下表记录部署情况。当天是否接单、是否有训练在跑，请在控制节点按[服务巡检与节点维护](05-operations.md)实时检查。

| 节点 | 当前职责 | 下次维护先看 |
| --- | --- | --- |
| [Controller-01](#controller) | 调度、记账、门户、监控、内网网关、OOD 文件共享 | 双网口由 NetworkManager 管理。配额定时器和仓库模板有差异。 |
| [A100-01](#a100) | 受控计算，8 张卡，每卡 4 份 | 下次重启复查网卡协商和数据盘。重装前另查受限维护记录。 |
| [RTX4070-01](#rtx4070-01) | 自由计算，1 张卡，每卡 2 份 | 当前使用系统网卡驱动。重启后验证启动等待和重复路由。 |
| [RTX4070-02](#rtx4070-02) | 自由计算，1 张卡，每卡 2 份 | 仍走校园网。显卡驱动由 NVIDIA 安装器维护，不能照搬一号机的升级步骤。 |
| RTX3090（待接入） | 尚未登记 | 等装机后实测 CPU、卡数、网卡和磁盘。按[新增计算节点](07-add-node-checklist.md)验收后再填正式主机名和版本。 |

## 系统与软件来源

内核和显卡驱动取运行时版本。CUDA 一栏查的是系统编译器 `nvcc`。用户环境和容器可另外提供 CUDA，不能从 `nvidia-smi` 顶部的版本号推断系统装了哪个工具包。

| 节点 | Ubuntu / 运行内核 | NVIDIA 驱动及来源 | 系统 CUDA |
| --- | --- | --- | --- |
| Controller-01 | 26.04.1 / 7.0.0-48 | 无计算卡配置 | 未见 `nvcc` |
| A100-01 | 24.04.4 / 6.8.0-124 | 580.126.20，NVIDIA 本地 APT 仓库，`nvidia-driver-580` | 12.0，Ubuntu 包 |
| RTX4070-01 | 24.04.4 / 7.0.0-44 | 580.196.07，Ubuntu 包 `nvidia-driver-580-open` | 12.0，Ubuntu 包 |
| RTX4070-02 | 24.04.3 / 6.14.0-37 | 580.126.09，NVIDIA 独立安装器 | 登录环境未见 `nvcc` |

控制节点的 `slurmctld`、`slurmdbd` 来自 Ubuntu 26.04 默认源，版本为 `25.11.2-1ubuntu2`。三台计算节点的 `slurmd` 都来自 `ppa:ubuntu-hpc/slurm-wlm-25.11`，版本为 `25.11.4-1ppa1`。这是现场记录。新增节点前另查可用更新，跨版本升级需统一安排记账、控制和计算服务。

## 哪些配置可以用仓库恢复

| 维护内容 | 从哪里查 | 覆盖范围 |
| --- | --- | --- |
| 管理员 SSH 和 sudo | [管理员初始化](../other/bootstrap-ansible.md)中的 `bootstrap.yml` | 三台计算节点均已执行。控制节点单向管理计算节点，工作站授权另管。不要为运行剧本恢复计算节点间的管理员互信。 |
| 内网主机名 | [内网解析](11-network-address-plan.md#cluster-hosts)中的 `cluster_hosts.yml` | 仅控制节点、A100 和 4070-01。只维护主机名映射。网卡由各机管理，内网固定租约在路由器上维护。 |
| 调度与共享份数 | `ansible/inventory/hosts.yml` 和各机 `host_vars` | 检查节点角色及资源声明。重跑配置剧本不会安装内核、驱动和 Slurm 软件包。 |
| 网页应用与共享目录 | [OOD 共享目录](10-shared-storage.md#ood)和[计算节点环境](08-compute-node-environment.md) | 控制节点导出 `/srv/epic/ood`，三台计算节点均配置按需挂载。JupyterLab、TensorBoard、Code Server、ttyd 的本机入口单独准备。 |
| 配额及报告 | `disk_quotas.yml`、各机 `disk_quotas` 和 `epic-disk-quota-collector.timer` | 目前只有控制节点和 A100 声明配额。磁盘初始化、阵列和挂载需本机核实。 |

`bootstrap.yml` 和 `cluster_hosts.yml` 都是独立剧本。三台计算节点都做过管理员初始化，不代表三台都已迁入内网。
{: .pg-note }

<a id="controller"></a>

## Controller-01 控制节点

`epic-cluster-controller-01` 的正式部署仓库在 `/srv/epic/repos/EPIC-Slurm-Cluster`，远端已切到 `EPIC-HUST/EPIC-Slurm-Cluster`。运行剧本前，在这个目录核对 `git status -sb` 和 `git rev-parse --short HEAD`。仓库更新和配置下发是两步。

- **网络** — Netplan 配置在 `/etc/netplan/50-epic-network.yaml`，由 NetworkManager 接管。校园网口 `wan0` 承担唯一默认路由，内网口 `lan0` 为 `192.168.77.251/24`。校园 DNS 已修正。即使 `systemd-networkd` 在运行，也要按接口确认实际管理者。
- **保留服务** — 控制节点仍提供 OOD 的 NFS 导出，蒲公英服务也在运行。不要套用计算节点的卸载步骤。
- **待核对** — `/home` 位于根文件系统，配额按 `/` 设置。本机采集仍用 `OnBootSec=2min` 和 `OnUnitActiveSec=5min`。仓库已改为每五分钟按时钟触发。下次部署配额前先看差异，部署后检查下一次触发时间和报告更新时间。

<a id="a100"></a>

## A100-01 受控节点

`epic-cluster-compute-a100-01` 已迁至内网 `192.168.77.10`。本机磁盘、配额和普通 SSH 会话的 GPU 限制另见 [A100 节点基线](09-a100-node-baseline.md)。重装或重新授权前，请与负责人核对受限维护记录中的系统完整性复核和凭据轮换进度。

- **网络已整理** — `systemd-networkd` 读取 Netplan 生成的配置。维护入口是 `/etc/netplan/01-network-all.yaml`。第二网口设为 `optional`，未接线时不阻塞启动。旧 cloud-init 网络文件已移除，`/etc/cloud/cloud.cfg.d/99-disable-network-config.cfg` 只关闭网络配置生成。
- **本机例外** — 主网口 `enp113s0f0np0` 使用 `i40e`，核查时为 2.5 Gbps。开机协商由本机 `/etc/systemd/system/epic-a100-link-modes.service` 辅助设置。该单元已启用，本次检查为 `inactive`。曾试用的 `.link` 配置已撤回，原启动镜像已恢复。
- **已处理** — 锐捷客户端、蒲公英和旧 NFS 服务端已移除，保留 NFS 客户端及 OOD 自动挂载。已清除重复的 Slurm 日志轮转条目，保留软件包的 `/etc/logrotate.d/slurmd`。
- **报告已验证** — 采集器已按新版日历定时器自然触发，控制节点收到的 `/workspace` 软限额报告已从误报的 1024 GiB 更正为 512 GiB。用户实际限额未变。
- **升级前核对** — Docker CE 29.2.1 带 Ubuntu 22.04 的 `jammy` 标记，原 Docker 源已禁用。现场安装的是 `nvidia-container-toolkit-base` 1.17.9，完整工具包未安装。先核实更新来源及 GPU 容器，再决定迁移方式。

**下次重启待验** — 查本次启动的协商服务日志、主网口速率和默认路由，确认第二网口未阻塞启动、cloud-init 没有重建旧配置。核对 `/workspace` 确实挂载在四盘 RAID0 上，再检查 OOD 报告。当前链路速率只能说明本次运行状态。

<a id="rtx4070-01"></a>

## RTX4070-01 内网自由节点

`epic-cluster-compute-rtx4070-01` 已迁至内网 `192.168.77.11`。NetworkManager 管理 `eno1`，配置保存在 `/etc/netplan/90-NM-*.yaml`。当前通过 DHCP 获取默认路由，使用 `r8169`，实测 2.5 Gbps。

- **保留但禁用** — 旧 `reset_wired_LAN_driver.service` 和 `r8125` 安装脚本仍在。不要当作开机必需项。临时测试用的 `slurmctld` 已禁用，本机运行 `slurmd`。
- **已清理** — 锐捷客户端、蒲公英、旧 NFS 服务端、独立的 `jupyter_lab.service` 和旧 KodBox 代理容器已移除。保留 OOD 的 JupyterLab 环境、NFS 客户端和 GPU 监控容器。
- **磁盘与容器** — `/home` 在系统盘上。第二块 NVMe 未纳入本次配置，没有 `/workspace`。Docker CE 29.7.2 和 NVIDIA Container Toolkit 1.20.0 由软件包管理。
- **下次重启待验** — 已处理 Plymouth 开机动画等待，在 GRUB 中去掉 `splash` 并保留 `quiet`，已删除重复的 `proto boot` 默认路由。重启后查 `systemctl list-jobs` 和 `ip -4 route show default`，确认启动完成且只剩一条 DHCP 默认路由。

<a id="rtx4070-02"></a>

## RTX4070-02 校园网自由节点

`epic-cluster-compute-rtx4070-02` 仍通过校园网 DHCP 出口运行。NetworkManager 管理 `eno1`，使用 `r8169`，实测 1 Gbps。Netplan 目录里同时存在 `50-cloud-init.yaml` 和 `90-NM-*.yaml`，不要照搬 A100 的清理步骤。

- **待迁移** — 本机将控制节点解析为校园网地址。控制节点本次无法按二号机主机名解析，已通过核实过的地址登录复查。Slurm 中能看到节点记录，也要单独验证 SSH 和 OOD。内网 `.50`、`.51` 均不能当作该机现址，迁移前查[地址分配记录](11-network-address-plan.md#rtx4070-02)。
- **驱动单独维护** — `/var/log/nvidia-installer.log` 的安装版本与当前驱动一致，`/usr/bin/nvidia-smi` 和 `/usr/bin/nvidia-uninstall` 均无 dpkg 归属。升级内核前先确认驱动重建和恢复方式，避免直接叠装 APT 驱动。Docker 和容器工具包与一号机版本相同，由软件包管理。
- **待验收** — 本机 `/home` 在系统盘上，未见 `/workspace`。复查时 OOD 自动挂载单元在等待访问，仅看到 `autofs`。按[共享目录检查](10-shared-storage.md#ood)用已授权的普通账号访问后确认出现 `nfs4`，再测试网页会话。

## 如何复核和更新

在**要维护的主机**上执行以下只读检查。网络配置以接口实际归属为准。查询软件包时先解析符号链接，例如 `slurmd` 在现有计算节点上指向 `slurmd-wlm`。

```bash
hostname
grep PRETTY_NAME /etc/os-release
uname -r
ls /etc/netplan/
ip -4 route show default
systemctl --failed --no-pager
findmnt -T /home -o TARGET,SOURCE,FSTYPE
apt-cache policy slurmctld slurmdbd slurmd slurm-client
for name in slurmctld slurmd nvidia-smi nvcc docker; do
  path=$(command -v "$name") || continue
  real=$(readlink -f "$path")
  printf '%s -> %s\n' "$name" "$real"
  dpkg-query -S "$real" || echo "需另查安装来源"
done
```

| 要确认什么 | 在对应主机上检查 |
| --- | --- |
| 哪个服务在管网卡 | NetworkManager 用 `nmcli device status`，networkd 用 `networkctl status 网卡名`。不要直接修改 `/run/systemd/network/` 下的生成文件。 |
| 本机服务从哪里启动 | 用 `systemctl cat 单元名` 查看文件和覆盖项，用 `journalctl -b -u 单元名` 查本次启动记录。 |
| A100 重启验证 | `cat /sys/class/net/enp113s0f0np0/speed` 应为 `2500`，`findmnt -M /workspace` 应返回独立挂载。 |
| 配额采集是否推进 | 在控制节点和 A100 分别查 `systemctl list-timers --all epic-disk-quota-collector.timer`，对照控制节点 `/srv/epic/ood/quota/` 的报告时间。 |

**交接时只更新发生变化的节点。** 在对应小节标注复核日期、配置入口、实际结果和下一步。重启验证通过后把结果写回原条目。只改了模板时保留现场差异。凭据、事件取证和备份位置留在受限记录中。
