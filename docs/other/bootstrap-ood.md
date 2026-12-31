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

在控制节点的主目录下载 OOD 4.2 软件源安装包，安装门户并启动 Apache 和 NFS。

```bash
cd ~
. /etc/os-release
sudo apt update
sudo apt install ca-certificates curl openssl apache2-utils nfs-kernel-server \
  rclone jq python3-yaml acl
curl -fLO "https://apt.osc.edu/ondemand/4.2/ondemand-release-web_4.2.0-${VERSION_CODENAME}_all.deb"
sudo apt install ./ondemand-release-web_4.2.0-${VERSION_CODENAME}_all.deb
sudo apt update
sudo apt install ondemand
sudo systemctl enable --now apache2 nfs-kernel-server
dpkg-query -W ondemand
```

软件包版本应为 4.2 系列。

## 3. 在控制节点安装 OOD exporter

从 [OSC 发布页](https://github.com/OSC/ondemand_exporter/releases)下载 Linux amd64 压缩包。将 `X.Y.Z` 换成下载的版本号，在下载目录执行。

```bash
tar -xzf ondemand_exporter-X.Y.Z.linux-amd64.tar.gz
sudo install ondemand_exporter-X.Y.Z.linux-amd64/ondemand_exporter /usr/bin/
ondemand_exporter --help
```

帮助信息应包含 `web.listen-address` 和 `path.passenger-status`。

## 4. 准备每台计算节点

按[计算节点环境安装第 7 节](../developer/08-compute-node-environment.md#7-ood-interactive-apps-运行时)安装 NFS 客户端、ttyd、JupyterLab、TensorBoard 和 Code Server。

## 5. 首次发布门户

在控制节点用[首批清单](bootstrap-ansible.md#first)发布门户和应用。

```bash
cd /srv/epic/repos/EPIC-Slurm-Cluster/ansible
sudo ansible-playbook playbooks/ood.yml -e @/root/epic-first/first.yml
```

## 6. 确认门户可用

```bash
sudo curl -I --cacert /etc/ood/tls/ood.crt https://epic-cluster-controller-01:8443/pun/sys/dashboard/
```

未登录时应返回 `401` 和 `WWW-Authenticate: Basic`。

接下来[部署监控](bootstrap-monitoring.md)。
