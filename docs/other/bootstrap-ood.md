---
layout: default
title: 门户与交互应用
parent: 部署指南
grand_parent: 超级管理员
nav_order: 4
---

# 门户与交互应用

## 1. 设置门户地址

在控制节点 `ansible/inventory/group_vars/all/ood.yml` 中填写 `ood_server_address`、`ood_server_ip_addresses` 和 `ood_https_port`。本例使用 `epic-cluster-controller-01` 和端口 `8443`。门户共享目录为 `/srv/epic/ood`。

## 2. 在控制节点安装 OOD

添加 OOD 4.2 软件源，安装门户并启动 Apache 和 NFS。

```bash
. /etc/os-release
sudo apt-get update
sudo apt-get install ca-certificates curl openssl apache2-utils nfs-kernel-server \
  rclone jq python3-yaml acl
tmpdir="$(mktemp -d)"
release="ondemand-release-web_4.2.0-${VERSION_CODENAME:?}_all.deb"
curl -fSL "https://apt.osc.edu/ondemand/4.2/$release" -o "$tmpdir/$release"
sudo apt-get install "$tmpdir/$release"
sudo apt-get update
sudo apt-get install ondemand
sudo systemctl enable --now apache2 nfs-kernel-server
dpkg-query -W ondemand
```

软件包版本应为 4.2 系列。

## 3. 在控制节点安装 OOD exporter

从 [OSC 发布页](https://github.com/OSC/ondemand_exporter/releases)选择 Linux amd64 版本，取得压缩包摘要。

```bash
read -rp 'Exporter 版本号（不带 v）: ' version
name="ondemand_exporter-${version:?}.linux-amd64"
curl -fsSL "https://api.github.com/repos/OSC/ondemand_exporter/releases/tags/v$version" |
  jq -r --arg file "$name.tar.gz" '.assets[] | select(.name == $file) | [.name, .digest] | @tsv'
```

输入摘要后安装。帮助信息应包含 `web.listen-address` 和 `path.passenger-status`。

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

## 4. 准备每台计算节点

按[计算节点环境安装第 7 节](../developer/08-compute-node-environment.md#7-ood-interactive-apps-运行时)安装 NFS 客户端、ttyd、JupyterLab、TensorBoard 和 Code Server。

## 5. 首次发布门户

在控制节点用[首批清单](bootstrap-ansible.md#first)发布门户和应用。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
epic_first playbooks/ood.yml
```

## 6. 确认门户可用

```bash
sudo curl --noproxy '*' --cacert /etc/ood/tls/ood.crt -sS -D - -o /dev/null \
  https://epic-cluster-controller-01:8443/pun/sys/dashboard/
```

未登录请求应收到 `401` 和 `WWW-Authenticate: Basic`。接下来[部署监控](bootstrap-monitoring.md)。
