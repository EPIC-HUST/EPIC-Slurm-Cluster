---
layout: default
title: Ansible 架构
parent: 开发者文档
nav_order: 2
---

# Ansible 架构

## 收敛顺序

`site.yml` 按依赖顺序执行身份、SSH、SlurmDBD、Account/Association、管理员权限、Slurm 强制策略、Grafana、监控、OOD 和配额。身份必须先于 SSH；记账和 Association 必须先于权限强制；监控和 OOD 依赖已经存在的 Slurm 与主机运行时。

常规修改先执行：

```bash
ansible-playbook playbooks/<name>.yml --syntax-check
ansible-playbook playbooks/<name>.yml --check --diff
ansible-playbook playbooks/<name>.yml
```

## 数据流

- Python filter 只计算计划，不修改主机。
- role task 负责读取现状、显示计划、阻止危险变更，再执行收敛。
- Jinja template 生成系统配置、OOD 菜单和监控 targets。
- `slurm_partitions.yml` 只定义主机和分区。每个用户的 `access[host]` 统一控制 SSH、Slurm 和 OOD 菜单，提交时由 SlurmDBD Association 执行授权。

OOD 的 HTTPS 入口为 `https://epic-cluster-controller-01:8443/`。端口由
`inventory/group_vars/all/ood.yml` 中的 `ood_https_port` 管理；不要手工修改
Apache 的 `ports.conf` 或 OOD 生成的 `ood-portal.conf`。

新增节点需要依次准备主机、声明 inventory 和 host vars、配置同名分区与授权，并完成监控、OOD 和作业验收；执行时使用[新增节点 Checklist](07-add-node-checklist.md)。Ansible 不负责安装跨发行版的软件包；SlurmDBD、Prometheus、Grafana、OOD 和 GPU exporter 的手工安装边界见[超级管理员文档](06-superadmin.md)。

<a id="registry"></a>

## 控制节点用户清单迁移

控制节点需有系统 Python、PyYAML、Ansible 和 `acl` 软件包，清单所在文件系统需支持 POSIX ACL。由超级管理员在控制节点操作。更新仓库前暂停其他用户管理操作和独立剧本，避开每日到期任务，待迁移验证通过后恢复。确认两个本地组都已存在。

```bash
getent group epic-operators epic-superadmins
command -v setfacl getfacl
```

### 已初始化的 JSON 清单升级

已有 `/srv/epic/registry/registry.json` 时，更新代码后直接执行以下命令，**不要重复运行 `init`**。预检失败请先解决报错。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster
sudo /usr/bin/python3 -I tools/epic_user.py migrate --check
sudo /usr/bin/python3 -I tools/epic_user.py migrate
sudo /usr/bin/python3 -I tools/epic_user.py validate
sudo /usr/bin/python3 -I tools/epic_user.py plan
getfacl -cp /srv/epic/registry /srv/epic/registry/registry.yml
```

迁移会保留清单版本、已部署基线、待处理任务和所有快照，逐份回读 YAML 核对内容后，将原 JSON 按原目录结构移到仅 root 可访问的 `/srv/epic/registry-json-backup/`。操作记录继续追加到 `history.jsonl`。迁移不会执行 Ansible 或改变线上账户。若中途退出，可以重跑。遇到同名但内容不同的 YAML 或已有同名备份时会停止，先核对差异再继续。

清单目录和 `snapshots/` 权限为 `0750`，YAML 和历史日志为 `0640`。命名 ACL 允许 `epic-operators` 与 `epic-superadmins` 两组读取文件、列出和进入目录。锁文件与临时部署请求仅 root 可读写。已有 YAML 清单也可以重跑 `migrate` 修复只读权限。

### 首次从旧版 Ansible 变量导入

全新控制节点若尚未建立两个管理组，先运行 `sudo groupadd --force epic-operators` 和 `sudo groupadd --force epic-superadmins` 创建空组，稍后由管理员剧本同步成员。

先将**同一旧版本**的 `ansible/vars/users.yml` 和 `ansible/vars/slurm_partitions.yml` 备份到控制节点私有目录。新版本的 `users.yml` 只负责加载用户数据。也可以用 `git show <旧提交>:ansible/vars/users.yml` 和同一提交的分区文件恢复迁移输入。迁移前暂停并发部署，确认备份完整，保留旧版本供核对。无需复制 secrets 文件。

以下命令假定旧文件位于 `/root/epic-legacy`，仓库已切换到新代码。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster
sudo /usr/bin/python3 -I tools/epic_user.py init /root/epic-legacy
sudo /usr/bin/python3 -I tools/epic_user.py validate
sudo /usr/bin/python3 -I tools/epic_user.py check --full
sudo /usr/bin/python3 -I tools/epic_user.py apply --full
```

迁移保留原有 SSH 列表，并一次性展开分区授权。用户或 Account 命中允许列表即可提交，拒绝列表优先。只有在已核对线上身份、密钥和 Slurm 关联与旧清单一致时，才可在首次 `init` 指定 `--adopt` 将旧清单作为基线，省略首次全量部署。初始化拒绝覆盖现有清单。只读检查不会推进基线。

完成初始化后按[管理员权限收敛](06-superadmin.md)检查并运行 `administrators.yml`，安装 `/usr/local/sbin/epic-user` 和 sudoers 入口。该工作包还会同步管理员组和 Slurm 管理员权限。命令由 sudo 调用，清单目录归 root，业务管理员没有直接写权限。部署仓库及其上级目录不能授予业务管理员写权限。业务管理员不能用此工具改管理员记录，管理员名单仍在 `administrators.yml` 维护。该角色还会安装 [OOD 用户管理页面](06-superadmin.md#epic-user-ui)和每日到期检查，不配置全量同步定时器。

### 保存与部署

- `/srv/epic/registry/registry.yml` 保存最新用户和组。每次命令在文件锁内读取，编辑校验通过后原子替换，操作人和差异记入 `history.jsonl`。
- `epic-user apply` 将同一版本的完整清单和分主机任务列表写入一次性请求，交给 `user_onboarding.yml`。分组和 Slurm 始终使用完整名单。普通增量不会重装 OOD、重启 PUN 或发布配额采集器。全量用户校准使用 `check --full` 和 `apply --full`，基础设施仍由独立剧本维护。
- `applied.yml` 保存成功部署的版本和延后主机任务。直接调用基础设施剧本时读取这一版本，避免发布尚未检查的编辑。首次 `apply` 前若未采用旧基线，只有 CLI 部署有候选快照。不要并发运行独立剧本。
- `inflight.yml` 保留失败或中断的执行范围。修复后再次 `plan`、`check`、`apply`。即使手工撤回了原变更，工具仍会复查可能部分生效的任务。成功后将清单保存为 `snapshots/<版本号>.yml`。历史快照不包含密码或用户文件。NFS 上线前只保存在控制节点。
- `sudo epic-user apply --defer <计算节点名>` 持续延后该节点。旧基线的 `pending` 会自动识别。恢复时给 `plan`、`check`、`apply` 分别传入 `--resume <计算节点名>`。这些选项仅适用于 epic-user，直接执行基础设施剧本时仍按剧本主机范围操作。查看[日常操作和离线节点恢复](../admin/users.md)。
- `ssh` 按主机列出本地授权任务，`ssh_key_source_users` 只列出补同步所需的额外公钥，`ood_remote_users` 指定控制节点上的 Remote Files 和停用登录处理范围。单独补齐计算节点时只读取已授权用户的现有公钥，缺失时停止，不重新生成。旧版 `inflight.yml` 未区分公钥读取和授权变更，首次重试仍会核对其中记录的控制节点任务，避免漏掉已部分执行的授权。不要直接删除重试文件。

运行 `python3 -m unittest discover -s tests` 验证 CLI、权限和失败重试。已有集群的身份锚点可执行 `sudo python3 tests/validate_identity_manifest.py /srv/epic/registry/registry.yml ansible/inventory/hosts.yml` 检查。

### 账户到期检查

`epic-user-expire.timer` 按北京时间每天 00:05 调用 `epic-user expire`，错过的执行在定时器恢复后补跑。服务失败后每隔 15 分钟重试。没有新到期用户和失败记录时直接返回。清单的日期判断使用北京时间，Linux shadow 账户到期按 UTC 日设置，控制节点定时器负责北京时间的回收。定时器延误、节点离线或部署失败时，实际限制可能迟于日期边界生效。

- 自动检查只读取 `applied.yml` 中已经部署的授权和日期。人工停用优先。已生效的自然到期状态保存在 `expired_users`；`disabled` 始终表示人工决定。作业、主目录和原授权的处理见[管理员说明](../admin/users.md)。
- `expiry-inflight.yml` 记录自动回收的重试范围。自动回收只继承人工部署的延后节点，不重放人工变更。已延后主机的任务保留在 `pending` 中，恢复后用 `apply --resume <计算节点名>` 补齐。
- 自然到期先在控制节点移除 OOD 登录并限制 Slurm，再处理计算节点。集群将用户关联的 `MaxSubmitJobs` 保留给到期机制。到期设为 0，读回验证后用 `scancel --ctld --state=PENDING` 限定用户和状态。保留原有关联让已运行作业结束。续期在授权同步成功后才清除该限制。部署前确认该字段未用于其他策略，遇到其他数值任务会停止。不能用手动设置相同的零值区分其他封禁原因。
- 排障时运行 `systemctl status epic-user-expire.timer` 和 `journalctl -u epic-user-expire.service`。若发现部分执行失败，核对 `sudo epic-user expire --check`，并检查 `sacctmgr -nP show assoc WOPLimits format=User,Account,Partition,MaxSubmitJobs`。
