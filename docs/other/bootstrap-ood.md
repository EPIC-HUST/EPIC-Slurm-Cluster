---
layout: default
title: 门户与交互应用
parent: 部署指南
grand_parent: 附录
nav_order: 4
---

# 门户与交互应用

完成[调度和记账配置](bootstrap-slurm.md)后，保持分区 `INACTIVE`。本章先让控制节点提供 Open OnDemand（OOD）门户、共享会话目录和监控端点，再检查每台计算节点能否访问会话文件。此时还没有门户密码，验收标准是 **HTTPS 要求认证、会话目录可用、exporter 能返回指标**。登录和实际提交放在[最终验收](bootstrap-acceptance.md)。

## 1. 确认主机和访问路径

在控制节点的部署仓库 `ansible/` 目录核对 `inventory/hosts.yml` 和 `inventory/group_vars/all/ood.yml`。下面使用仓库的主机名和端口。若要更换地址，先核对下表，再发布配置。

| 路径 | 首次部署前要确认的条件 |
| --- | --- |
| 浏览器 → 门户 | `ood_servers` 只含主控制节点。客户端能解析 `epic-cluster-controller-01`，或使用 `ood_server_ip_addresses` 中实际分配给它的固定 IP。Apache 和证书共用这份列表，HTTPS 端口为 `8443`。 |
| 门户 → 计算节点 | 控制节点能按主机名访问 SFTP 和应用临时监听的端口。门户代理只接受匹配 `roles/ood_controller/templates/ood_portal.yml.j2` 中 `host_regex` 的主机名。应用端口仅供受信任的内部连接使用。 |
| 计算节点 → 门户 | 各节点能在内网解析控制节点名并访问 NFS。导出规则使用计算节点的 `ansible_host`，未设置时使用 inventory 主机名。确认解析地址与 NFS 客户端实际来源一致。 |
| Prometheus → 门户 | `ood_exporter_port` 和 `monitoring.yml` 中的 `monitoring_ood_exporter_port` 都为 `9301`。将这个端口的访问限制在采集端。 |

只共享 `/srv/epic/ood`。用户的 Home、工作目录和 Slurm 状态留在各自的主机。先确认共享路径没有其他挂载或待保留的文件。控制节点和计算节点上，首批用户的 UID、主 GID 必须一致。控制节点还要有 `administrator` 同名用户和组，供配额报告使用。

## 2. 在控制节点安装 OOD

以下命令由具备 sudo 权限的管理员分段执行。核对[官方安装说明](https://osc.github.io/ood-documentation/latest/installation/install-software.html)和 [OSC 软件源](https://apt.osc.edu/ondemand/4.2/)。本指南使用 Ubuntu 24.04 和 OOD 4.2。确认系统代号为 `noble`、架构为 `amd64` 后再继续。

```bash
. /etc/os-release
printf '%s %s\n' "$ID" "$VERSION_CODENAME"
dpkg --print-architecture
sudo apt-get update
sudo apt-get install ca-certificates curl openssl apache2-utils nfs-kernel-server \
  rclone jq python3-yaml acl
getent passwd administrator
getent group administrator
/usr/bin/python3 -I -c 'import yaml'
```

下载匹配系统代号的软件源包。检查包名、版本及来源，确认无误后再安装。`4.2.0` 是软件源包版本，实际安装的门户版本由 `apt-cache policy` 列出。

```bash
tmpdir="$(mktemp -d)"
release="ondemand-release-web_4.2.0-${VERSION_CODENAME:?}_all.deb"
curl -fSL "https://apt.osc.edu/ondemand/4.2/$release" -o "$tmpdir/$release"
dpkg-deb --info "$tmpdir/$release"
sudo apt-get install "$tmpdir/$release"
sudo apt-get update
apt-cache policy ondemand
sudo apt-get --simulate install ondemand
```

确认候选版本属于 4.2 系列，依赖变更不影响已装的 Slurm 和系统服务，再执行安装。Apache 和 NFS 可能在安装时启动，先限制访问来源，等 HTTPS 和认证检查通过后再对用户开放。

```bash
sudo apt-get install ondemand
dpkg-query -W ondemand
sudo systemctl enable --now apache2 nfs-kernel-server
sudo test -x /opt/ood/ood-portal-generator/sbin/update_ood_portal
sudo test -x /opt/ood/nginx_stage/sbin/nginx_stage
sudo test -x /usr/sbin/passenger-status
test -d /var/www/ood/apps/sys
rclone version
```

## 3. 在控制节点安装 OOD exporter

`ood.yml` 会立即启动 `ondemand_exporter.service`。该服务以 root 运行，调用 `/usr/sbin/passenger-status`。从 [OSC 发布页](https://github.com/OSC/ondemand_exporter/releases)选择兼容的 Linux amd64 版本。可用下列命令查看 GitHub 记录的[发布文件摘要](https://docs.github.com/en/rest/releases/assets)。

```bash
read -rp 'Exporter 版本号（不带 v）: ' version
name="ondemand_exporter-${version:?}.linux-amd64"
curl -fsSL "https://api.github.com/repos/OSC/ondemand_exporter/releases/tags/v$version" |
  jq -r --arg file "$name.tar.gz" '.assets[] | select(.name == $file) | [.name, .digest] | @tsv'
```

核对文件名和摘要。若摘要为空，先从可信发布记录取得校验值。输入 SHA-256 时去掉 `sha256:` 前缀。校验或解压失败时停止安装。

```bash
read -rp '压缩包 SHA-256: ' digest
tmpdir="$(mktemp -d)"
url="https://github.com/OSC/ondemand_exporter/releases/download/v$version"
curl -fSL "$url/$name.tar.gz" -o "$tmpdir/$name.tar.gz" &&
  printf '%s  %s\n' "${digest:?}" "$tmpdir/$name.tar.gz" | sha256sum -c - &&
  tar -xzf "$tmpdir/$name.tar.gz" -C "$tmpdir" "$name/ondemand_exporter" &&
  sudo install -o root -g root -m 0755 "$tmpdir/$name/ondemand_exporter" /usr/bin/ondemand_exporter
/usr/bin/ondemand_exporter --help 2>&1 | grep -E 'web.listen-address|path.passenger-status'
```

确认帮助中包含两个参数。若缺少程序、参数或 Passenger 工具，先核对[上游运行条件](https://github.com/OSC/ondemand_exporter)和仓库中的 `ondemand_exporter.service.j2`。先解决版本或路径差异，再运行剧本。

## 4. 准备每台计算节点

若没有基准机，先在第一台计算节点按下面的方法取得候选版本。核对 [JupyterLab](https://pypi.org/project/jupyterlab/)、[TensorBoard](https://pypi.org/project/tensorboard/) 和 [code-server](https://github.com/coder/code-server/releases) 的正式发布信息。下方四个变量供运行时安装步骤直接使用。

```bash
sudo apt-get update
apt-cache policy ttyd
read -rp 'ttyd 的完整候选版本号: ' TTYD_VERSION
read -rp 'JupyterLab 版本号: ' JUPYTERLAB_VERSION
read -rp 'TensorBoard 版本号: ' TENSORBOARD_VERSION
read -rp 'code-server 版本号（不带 v）: ' CODE_SERVER_VERSION
```

按[运行时安装步骤](../developer/08-compute-node-environment.md#7-ood-interactive-apps-运行时)准备 NFS 客户端、OpenSSL、jq、curl、Python 虚拟环境和四个应用。首台机器跳过读取基准机版本的代码块，从模拟安装 `ttyd` 开始。验收后将相同版本用于其余节点。在每台计算节点检查以下命令。

```bash
getent hosts epic-cluster-controller-01
dpkg-query -W nfs-common openssl jq curl
/usr/local/bin/code-server --version
/usr/bin/ttyd --version
/opt/jupyterlab/bin/jupyter-lab --version
/opt/tensorboard/bin/tensorboard --version
```

四个程序必须能由普通用户执行。`ood_compute` 会逐项检查标准路径。`IAPP_script` 提交批处理脚本，`LINK_grafana` 打开监控页面，两者都没有单独的计算节点服务。Remote Files 由控制节点的 rclone 通过 SFTP 连接获准 SSH 访问的主机。

## 5. 首次发布门户

回到控制节点，使用[首批清单和 Bash 函数](bootstrap-ansible.md)。确认目标覆盖门户和全部计算节点。首次创建目录、文件与符号链接时，`--check` 不会真正创建前置目录，先检查语法和主机范围，再正式执行。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
type epic_first
epic_first playbooks/ood.yml --syntax-check
epic_first playbooks/ood.yml --list-hosts
epic_first playbooks/ood.yml
```

按执行顺序检查结果。任一主机出现 `failed` 或 `unreachable` 时，先修复该主机并补跑本剧本。已成功的步骤可能已经生效。

1. `ood_controller` 配置 Slurm 适配器、首页、认证、证书和会话目录。它向计算节点导出 `/srv/epic/ood`，保留 `root_squash`，启动 exporter 和首页节点快照定时器。
2. `ood_compute` 检查运行时并启用 `srv-epic-ood.automount`。访问时才挂载，空闲 300 秒可自动卸载。
3. `ood_apps` 把应用从仓库 `apps/` 发布到 `/opt/ood_apps/epic/`，在 `/var/www/ood/apps/sys/` 建立链接，同时发布作业模板、分区菜单和各用户的 rclone 配置。分区菜单按 `slurm` 授权生成，远程文件列表按 `ssh` 授权生成。用户管理应用由后续的 `administrators.yml` 单独发布。

门户配置变更会触发 Apache 配置生成和重启。应用或用户 Web 运行环境变更可能清理所有用户的 Nginx 进程（PUN）。重新发布已有站点时要预留连接中断时间。证书不存在或 OpenSSL 配置变化时会重新生成自签证书和私钥，需重新核验指纹。
{: .pg-warn }

## 6. 检查门户、认证和挂载

在**控制节点**检查服务和文件权限。预期 Apache 报 `Syntax OK`，服务和定时器均为 `active`。`/etc/ood/auth` 和 `htpasswd` 应属 `root:www-data`，权限分别为 `0750`、`0640`。首次发布只创建空密码文件。`/etc/ood/tls` 只允许 root 进入。

```bash
sudo apache2ctl configtest
sudo apache2ctl -S
systemctl is-active apache2 nfs-kernel-server ondemand_exporter epic-ood-nodes.timer
sudo stat -c '%U:%G %a %n' /etc/ood/auth /etc/ood/auth/htpasswd /etc/ood/tls
sudo openssl x509 -in /etc/ood/tls/ood.crt -noout -dates -ext subjectAltName -fingerprint -sha256
sudo curl --noproxy '*' --cacert /etc/ood/tls/ood.crt -sS -D - -o /dev/null \
  https://epic-cluster-controller-01:8443/pun/sys/dashboard/
curl -fsS http://127.0.0.1:9301/metrics | sed -n '1,3p'
sudo exportfs -v
```

无凭据访问 Dashboard 应返回 `401` 和 `WWW-Authenticate: Basic`。证书的名称、IP 和有效期应符合配置。通过可信渠道把指纹交给客户端核对。若出现默认站点、证书错误或连接失败，检查 `apache2ctl -S`、`/etc/ood/config/ood_portal.yml` 和 `sudo journalctl -u apache2 -b`。若只有指标端口失败，查 `sudo journalctl -u ondemand_exporter -b` 和 Passenger 工具路径。

在**每台计算节点**实际触发一次挂载。`findmnt` 应显示来源为门户的 `/srv/epic/ood`，类型为 `nfs` 或 `nfs4`。

```bash
systemctl is-active srv-epic-ood.automount
ls -ld /srv/epic/ood/users
findmnt -T /srv/epic/ood/users
```

在控制节点和第一台 4070 上，用首批清单中的 `smoketest` 检查两个会话目录。两端都应显示 UID/GID 10001 和两个 `OK`。挂载失败时按[会话目录排查](../troubleshooting/08-ood-session-storage.md)核对导出范围和数字身份。

```bash
login=smoketest
id "$login"
for app in dashboard myjobs; do
  path="/srv/epic/ood/users/$login/ondemand/data/sys/$app"
  sudo -u "$login" test -x "$path" && sudo -u "$login" test -w "$path" && echo "$app OK"
done
```

在控制节点核对两个账户的远程文件列表。按示例授权，`opslead` 应列出 A100，`smoketest` 没有 SSH 授权，列表应为空。后者仍有第一台 4070 的 Slurm 提交权。

```bash
sudo -iu opslead rclone listremotes
sudo -iu smoketest rclone listremotes
```

此时 `epic-ood-nodes.service` 会因缺少 `/srv/epic/registry/applied.yml` 跳过采集。等正式部署用户后，再检查首页节点快照。下一步安装[监控与仪表盘](bootstrap-monitoring.md)，届时再检查 Grafana 链接和 Prometheus 的 `open-ondemand` 目标。
