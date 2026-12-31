---
layout: default
title: 文档导航
nav_order: 1
---

<div class="peppa-banner">
  <div>
    <h1 id="epic-集群文档">EPIC 集群文档</h1>
    <p>选你今天要做的事，从第一步开始。</p>
    <div class="epic-actions">
      <a href="https://epic-cluster-controller-01:8443/">进入集群</a>
      <a href="{{ '/user/01-quick-start.html' | relative_url }}">第一次登录</a>
      <a href="{{ '/troubleshooting/index.html' | relative_url }}">遇到问题</a>
    </div>
  </div>
  <img src="{{ '/assets/img/peppa-home.png' | relative_url }}" alt="佩奇一家">
</div>

<a id="按读者查找"></a>
<a id="文档与维护入口"></a>

## 你要做什么？

<div class="epic-grid">
  <a href="{{ '/user/index.html' | relative_url }}">
    <strong>一般用户</strong>
    <span>我要运行实验。登录网页、申请显卡、提交训练、取回结果。</span>
  </a>
  <a href="{{ '/admin/index.html' | relative_url }}">
    <strong>一般管理员</strong>
    <span>我要管理账号。查用户、开户、改权限、续期、停用和恢复。</span>
  </a>
  <a href="{{ '/developer/operations.html' | relative_url }}">
    <strong>超级管理员</strong>
    <span>维护服务器、增加节点、部署服务和处理故障。</span>
  </a>
</div>

<a id="常用入口"></a>
<a id="今天想做什么"></a>

## 从正在做的事继续

| 现在的情况 | 下一步 |
| --- | --- |
| 第一次用集群，浏览器打不开登录页 | [配置门户地址](user/01-quick-start.md#hosts) |
| 想跑自己的程序 | [跑一次 GPU 训练](user/first-training.md) · [提交已有脚本](user/scripts.md) · [连接 VS Code](user/06-ssh-connect.md) |
| 不知道该申请多少资源、文件放在哪 | [选 CPU 和 GPU](user/04-shared-resources.md) · [存数据和配环境](user/05-storage.md) |
| 有同学入组、转组或离开 | [管理用户](admin/index.md) · [查管理员命令](admin/commands.md) |
| 要查服务器、重启或加机器 | [各节点维护状态](developer/12-node-maintenance.md) · [安排维护](developer/05-operations.md#maintenance) · [新增计算节点](developer/07-add-node-checklist.md) |

## 常见故障

- 作业有编号，先看[一直排队](troubleshooting/01-job-pending.md)、[运行失败](troubleshooting/02-job-failed.md)、[显示完成却没有结果](troubleshooting/17-job-finishes-immediately.md)。
- 应用或文件有问题，查[网页连不上](troubleshooting/03-interactive-app.md)、[看不到 GPU](troubleshooting/04-gpu-visibility.md)、[磁盘空间不足](troubleshooting/05-disk-space.md)。
- 管理员查[开户后不能用](admin/index.md#用户检查或部署失败)或[同一台机器上多人异常](troubleshooting/index.md#developer-troubleshooting)。
