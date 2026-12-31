---
layout: default
title: 任免管理员与维护门户
parent: 超级管理员
nav_order: 7
---

<a id="超级管理员操作"></a>

# 任免管理员与维护门户

[任免管理员](#管理员权限收敛) · [重设密码](#admin-password) · [更新门户](#epic-user-ui) · [整站部署](#完整站点收敛)

## 权限边界

管理员名单保存在 `ansible/vars/administrators.yml`。

| 名单 | Linux 组 | sudoers 模板授予的权限 | Slurm 管理级别 |
| --- | --- | --- | --- |
| `epic_superadministrators` | `epic-superadmins` | 完整 sudo，部分网页操作免密 | `Administrator` |
| `epic_operators` | `epic-operators` | 免密运行 `/usr/local/sbin/epic-user` | `Operator` |
| 其他受管用户 | 不属于上述两组 | 此模板不授权 | `None` |

两份名单重叠时，Slurm 取 `Administrator`。Linux 组分别同步，因此还要检查两组授权的叠加效果。只给管理员增加计算节点或换组时，由超级管理员用网页[编辑资源权限](../admin/index.md#谁能调整管理员权限)或 `epic-user edit`，保留管理员名单不变。

### 执行命令前

在[控制节点终端](../user/07-cmd-access.md)定义 `epic_playbook`，后续命令在同一终端执行。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
epic_playbook() (
  cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible || exit 1
  sudo /usr/bin/env ANSIBLE_CONFIG="$PWD/ansible.cfg" /usr/bin/ansible-playbook "$@"
)
```

## 首次部署顺序

新集群按[部署指南](../other/03-development-records.md)安装。旧版清单按[迁移步骤](registry.md)导入。

<a id="管理员权限收敛"></a>

## 修改管理员名单并验证权限

### 1. 选定要改的名单

任命时把已部署、永久有效的用户名加入上表对应名单。撤销时从相应名单移除，保留用户记录。

<a id="2-检查并部署名单"></a>

### 2. 部署名单

[同步仓库](../other/01-lab-deployment.md#deploy-revision)后执行以下命令。将 `exampleuser` 换成实际用户名。

```bash
epic_playbook playbooks/administrators.yml
id exampleuser
sudo sacctmgr show user Name=exampleuser format=User,AdminLevel
```

Linux 组和 Slurm 的 `AdminLevel` 应与上表对应。重新登录后组权限生效。

<a id="admin-password"></a>

## 管理员忘了门户密码

在控制节点将 `exampleuser` 换成实际管理员账号，按提示输入两次新密码。

```bash
sudo htpasswd -B -C 10 /etc/ood/auth/htpasswd exampleuser
```

用新密码登录门户，确认能进入首页。

<a id="ssh-incident"></a>

## 接到 SSH 私钥泄露报告

由超级管理员在受影响的主机上撤销旧公钥、替换密钥。重新连接时，旧密钥应被拒绝，新密钥只能访问获授权的节点。

<a id="epic-user-ui"></a>

## 安装 OOD 用户管理页面

首次安装执行 `epic_playbook playbooks/administrators.yml`。更新已有站点时，按要改的内容选一条命令。

| 更新范围 | 命令 |
| --- | --- |
| 用户管理应用和入口 | `epic_playbook playbooks/administrators.yml --tags epic_user_ui` |
| 仅首页 | `epic_playbook playbooks/administrators.yml --tags epic_user_dashboard` |

用管理员账号打开 **Pinned Apps → User Management**，应能查看用户目录。

<a id="dashboard"></a>

### 验收 Dashboard 和节点快照

刷新 OOD 首页，**Node Status** 应列出主机和本人的授权。快照每 30 秒更新一次。

### 检查保存和部署权限

在「待部署」查看失败任务。按页面给出的服务单元名查询日志，例如 `sudo journalctl -u epic-user-web-123.service --no-pager`。按[失败任务](../admin/index.md#用户检查或部署失败)定位。

## 软件和凭据

`slurmdbd.yml` 读取加密的 `vars/secrets.yml`。已有 Vault 文件如需修改，使用 `sudo /usr/bin/ansible-vault edit vars/secrets.yml`，不要重新创建或随意轮换密码。仅在新建独立配置、确认文件不存在时，参照 `vars/secrets.example.yml` 使用 `sudo /usr/bin/ansible-vault create vars/secrets.yml`。`slurmdbd_storage_password` 要求 64 位小写十六进制值，可在私密终端用 `openssl rand -hex 32` 生成。Vault 解锁口令和数据库密码分开保管，日志、截图和仓库中都不能出现明文。

## 新增节点

[新增计算节点](07-add-node-checklist.md) · [计算节点环境安装](08-compute-node-environment.md)

<a id="完整站点收敛"></a>

## 一次更新整个站点

已有集群做整站更新时执行下列命令，按提示输入 Vault 密码。所有主机应显示 `failed=0`、`unreachable=0`。

```bash
epic_playbook playbooks/site.yml --ask-vault-pass
```

| 顺序 | `playbooks/` 下的剧本 | 进入下一步前检查 |
| --- | --- | --- |
| 1–2 | `users.yml` → `ssh_access.yml` | 先同步身份，再分发 SSH 公钥。 |
| 3–4 | `slurmdbd.yml` → `slurm_associations.yml` | MariaDB、SlurmDBD 和已有集群记录可用。检查 Account、QoS 和每个分区的授权。 |
| 5–6 | `administrators.yml` → `slurm.yml` | 管理员组、sudoers 和 Slurm 管理级别正确，再启用记账强制、公平份额和预留策略。 |
| 7–8 | `grafana.yml` → `monitoring.yml` | Grafana 和 Prometheus 正常，检查 exporter 目标。 |

## 超级管理员日常检查

[服务状态](05-operations.md#服务状态) · [节点维护](05-operations.md#maintenance)

## 紧急恢复

[备份与恢复](backup-recovery.md) · [故障排查](../troubleshooting/index.md)
