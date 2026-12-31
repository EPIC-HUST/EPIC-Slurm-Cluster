---
layout: default
title: 各节点维护状态
parent: 超级管理员
nav_order: 2
has_children: true
has_toc: false
---

# 各节点维护状态

**记录日期为 2026-12-31，3090 于 2027-01-01 复核。** 点击节点名查看本机配置与维护进度。[新增计算节点](07-add-node-checklist.md) · [重启计算节点](05-operations.md#maintenance)

| 节点 | 当前职责 | 下次维护先看 |
| --- | --- | --- |
| <a id="controller"></a><a id="controller-01-控制节点"></a>[Controller-01](nodes/controller-01.md) | 调度、记账、门户、监控、内网网关、OOD 文件共享 | 双网口由 NetworkManager 管理。配额定时器和仓库模板有差异。 |
| <a id="a100"></a><a id="a100-01-受控节点"></a>[A100-01](nodes/a100-01.md) | 受控计算，8 张卡，每卡 4 份 | 下次重启复查网卡协商和数据盘。重装前另查受限维护记录。 |
| <a id="rtx4070-01"></a><a id="rtx4070-01-内网自由节点"></a>[RTX4070-01](nodes/rtx4070-01.md) | 自由计算，1 张卡，每卡 2 份 | 当前使用系统网卡驱动。重启后验证启动等待和重复路由。 |
| <a id="rtx4070-02"></a><a id="rtx4070-02-校园网自由节点"></a>[RTX4070-02](nodes/rtx4070-02.md) | 自由计算，1 张卡，每卡 2 份 | 仍走校园网。显卡驱动由 NVIDIA 安装器维护，不能照搬一号机的升级步骤。 |
| <a id="rtx3090-01"></a><a id="rtx3090-01-待纳管"></a>[RTX3090-01](nodes/rtx3090-01.md) | 受控计算，已注册 Slurm | 已验证块设备、IPMI 和 GPU 访问限制。下次开机复查[网卡协商与两卷配额](../troubleshooting/18-3090-network-quota.md)。 |

## 系统与软件来源

内核和显卡驱动取运行时版本。CUDA 一栏查的是系统编译器 `nvcc`。用户环境和容器可另外提供 CUDA，不能从 `nvidia-smi` 顶部的版本号推断系统装了哪个工具包。

| 节点 | Ubuntu / 运行内核 | NVIDIA 驱动及来源 | 系统 CUDA |
| --- | --- | --- | --- |
| Controller-01 | 26.04.1 / 7.0.0-48 | 无计算卡配置 | 未见 `nvcc` |
| A100-01 | 24.04.4 / 6.8.0-124 | 580.126.20，NVIDIA 本地 APT 仓库，`nvidia-driver-580` | 12.0，Ubuntu 包 |
| RTX4070-01 | 24.04.4 / 7.0.0-44 | 580.196.07，Ubuntu 包 `nvidia-driver-580-open` | 12.0，Ubuntu 包 |
| RTX4070-02 | 24.04.3 / 6.14.0-37 | 580.126.09，NVIDIA 独立安装器 | 登录环境未见 `nvcc` |
| RTX3090-01 | 26.04.1 / 7.0.0-56 | 595.112.13，来源待核实 | 已装 13.5 工具包，SSH 环境未找到 `nvcc` |

控制节点的 `slurmctld`、`slurmdbd` 来自 Ubuntu 26.04 默认源，版本为 `25.11.2-1ubuntu2`。3090 的 `slurmd` 也为 `25.11.2-1ubuntu2`。A100 和两台 4070 的 `slurmd` 来自 `ppa:ubuntu-hpc/slurm-wlm-25.11`，版本为 `25.11.4-1ppa1`。这是现场记录。新增节点前另查可用更新，跨版本升级需统一安排记账、控制和计算服务。

## 哪些配置可以用仓库恢复

| 维护内容 | 从哪里查 | 覆盖范围 |
| --- | --- | --- |
| 管理员 SSH 和 sudo | [管理员初始化](07-add-node-checklist.md#verify-ssh)中的 `bootstrap.yml` | 三台计算节点均已执行。控制节点单向管理计算节点，工作站授权另管。不要为运行剧本恢复计算节点间的管理员互信。 |
| 内网主机名 | [内网解析](11-network-address-plan.md#cluster-hosts)中的 `cluster_hosts.yml` | 仅控制节点、A100 和 4070-01。只维护主机名映射。网卡由各机管理，内网固定租约在路由器上维护。 |
| 调度与共享份数 | `ansible/inventory/hosts.yml` 和各机 `host_vars` | 检查节点角色及资源声明。重跑配置剧本不会安装内核、驱动和 Slurm 软件包。 |
| 网页应用与共享目录 | [OOD 共享目录](10-shared-storage.md#ood)和[网页应用运行环境](07-add-node-checklist.md#7-ood-interactive-apps-运行时) | 控制节点导出 `/srv/epic/ood`，三台计算节点均配置按需挂载。JupyterLab、TensorBoard、Code Server、ttyd 的本机入口单独准备。 |
| 配额及报告 | `disk_quotas.yml`、各机 `disk_quotas` 和 `epic-disk-quota-collector.timer` | 控制节点、A100 和 3090 已声明配额。先确认各机文件系统已开启用户配额，再发布限额和报告。 |

`bootstrap.yml` 和 `cluster_hosts.yml` 都是独立剧本。三台计算节点都做过管理员初始化，不代表三台都已迁入内网。
{: .pg-note }

## 如何复核和更新

只查询本次变更涉及的项目，在对应节点页更新结果。

| 要确认什么 | 在对应主机上检查 |
| --- | --- |
| 哪个服务在管网卡 | NetworkManager 用 `nmcli device status`，networkd 用 `networkctl status 网卡名`。不要直接修改 `/run/systemd/network/` 下的生成文件。 |
| 本机服务从哪里启动 | 用 `systemctl cat 单元名` 查看文件和覆盖项，用 `journalctl -b -u 单元名` 查本次启动记录。 |
| 配额采集是否推进 | 在已配置配额的机器上查 `systemctl list-timers --all epic-disk-quota-collector.timer`，对照控制节点 `/srv/epic/ood/quota/` 的报告时间。 |

## 给新主机增加维护页

在 `docs/developer/nodes/` 中复制同类节点的页面，以机器短名命名，例如 `rtx3090-01.md`。更新 `title`、一级标题和 `nav_order`，保留 `parent: 各节点维护状态` 和 `grand_parent: 系统运维`。在本页首表加上新页面链接，同步更新软件版本表和[地址分配记录](11-network-address-plan.md#地址分配)。

填写主机名、角色、地址、已安装版本和本机配置。在本页的节点表中添加链接，打开链接确认记录对应新机。
