---
layout: default
title: 部署指南
parent: 附录
nav_order: 4
has_children: true
has_toc: false
---

<a id="开发记录索引"></a>

# 部署指南

从四台空机开始，最后用一个普通账号登录门户，在获准节点上运行 GPU 作业，再从记账、监控和磁盘配额里查到结果。全程保留控制台和初装账号，验收结束后才开放用户入口。

如果只需要恢复控制节点的 NAT，直接看[网关配置、验证与回退](bootstrap-network.md)。给运行中的集群加一台机器用[新增节点清单](../developer/07-add-node-checklist.md)，更新已有服务用[实验室部署操作](01-lab-deployment.md)。
{: .pg-tip }

<a id="已恢复内容的去向"></a>

## 先分清新建和恢复

- **独立新建**。以下示例使用当前仓库的主机名、角色和分区，在隔离网络部署。另建站点要先替换地址、域名、证书、管理员、用户编号和密钥。示例账号只用于演示首轮授权。
- **重装原集群**。停收作业并备份后，先核对原盘、UID/GID、主机指纹、MUNGE 密钥、Vault、TLS、门户密码文件、Slurm 状态目录、记账数据库和整个 `/srv/epic/registry/`。用同版本恢复已验证的备份，核对数据库中的集群名和原清单后再接回节点。凡是要求“空盘”“首次生成”“空库”的步骤都跳过。没有可靠备份时先保全现场，空库和示例用户无法还原原有身份与历史。

## 0. 安装系统，认清磁盘

准备一台双网口控制节点、三台计算节点、内网交换机或企业路由器，以及独立于 SSH 的控制台。用 Ubuntu Server 24.04 LTS amd64 安装介质逐台安装。选择 OpenSSH Server，在每台机器上建立首个本地维护账号 `administrator`，保留 sudo 权限。各机使用独立主机密钥。无外网的计算节点先用安装介质完成基本系统，联网后再更新。

| 安装时填入的主机名 | 存储与角色 |
| --- | --- |
| `epic-cluster-controller-01` | 系统盘 ext4，`/home` 在 `/` 上。运行网关、Ansible、调度、记账、门户和监控 |
| `epic-cluster-compute-a100-01` | 系统盘分出独立 ext4 `/home`。四块数据盘组成 RAID0，挂载到 `/workspace`。GPU 由 Slurm 分配 |
| `epic-cluster-compute-rtx4070-01`、`epic-cluster-compute-rtx4070-02` | 各自使用本地主目录。允许获授权的 SSH 工作负载与 Slurm 作业并存 |

在安装器的自定义存储页面按序列号核对磁盘。引导分区和根分区留在系统盘。A100 的四块**空白**数据盘各划一个同等大小的 RAID 成员，选择创建软件 RAID、级别 0，只选这四个成员，在阵列设备上创建 ext4 并指定 `/workspace`。提交前逐行检查格式化清单。任一成员盘损坏都可能丢失整个阵列，重要数据另行备份。
{: .pg-warn }

重启后在各机本地检查。主机名要与上表完全一致，维护账号应是同一个 UID/GID（新装通常为 1000），能正常使用 sudo。检查 `findmnt` 的 TARGET 列，控制节点查 `/home` 应返回 `/`，A100 应返回 `/home`。在创建任何受管账号前确认挂载正确。

```bash
hostnamectl --static
id administrator
sudo -v
lsblk -o NAME,SERIAL,SIZE,TYPE,FSTYPE,MOUNTPOINTS
findmnt -T /home
sudo findmnt --verify
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

仅在 A100 上再查 `cat /proc/mdstat` 和 `findmnt -M /workspace`，确认四个成员齐全，挂载源是阵列。趁此时机器还空闲，按[启用 ext4 用户配额](bootstrap-acceptance.md#quota)完成需要离线操作的部分，然后回到第一步。

<a id="从-git-查看原文"></a>

## 按依赖顺序部署

| 阶段 | 进入下一阶段的条件 |
| --- | --- |
| 1 · [控制节点网关与内网](bootstrap-network.md) | 计算节点租约与实际地址一致，重启后仍从控制节点出网 |
| 2 · [Ansible 与首批用户](bootstrap-ansible.md) | 主机名与内网地址双向解析正确，全部主机通过提权测试，首批 UID/GID 一致，公钥只发到授权节点 |
| 3 · [Slurm 与记账服务](bootstrap-slurm.md) | 节点注册、集群记账和用户关联均可查，分区暂不接收作业 |
| 4 · [门户与交互应用](bootstrap-ood.md) | HTTPS、认证、会话目录和计算节点运行时就绪 |
| 5 · [监控与仪表盘](bootstrap-monitoring.md) | Prometheus 能抓取目标，Grafana 可查到样本 |
| 6 · [配额、开放与验收](bootstrap-acceptance.md) | 首次全量部署成功，管理员权限正确，普通账号通过正反两组测试 |

**为什么不能直接运行 `site.yml`？** 普通剧本默认读取上一次成功部署的 `applied.yml`。空机还没有这份文件，第一次全量部署又需要已经能工作的记账服务、门户目录和配额。第二步先用一份固定的首批名单建立身份，后续逐项准备服务，第六步才由 `epic-user` 写入真实基线。

每过一关就记下主机、仓库提交号、实际版本、配置备份位置和验证结果。某一步失败，保留输出，修复后从该步重新检查。不要用重装、重置密码或重新初始化用户清单来重跑整条流程。
