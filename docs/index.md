---
layout: default
title: 文档导航
nav_order: 2
---

<div class="peppa-banner">
  <div>
    <h1 id="epic-集群文档">EPIC 集群文档</h1>
    <p>第一次来？跟佩奇一起打开 JupyterLab，看看你的 Python 代码跑在哪台机器上。</p>
    <div class="epic-actions">
      <a href="{{ '/user/01-quick-start.html' | relative_url }}">快速开始</a>
      <a href="https://epic-cluster-controller-01:8443/">进入集群</a>
      <a href="https://github.com/epic-hust/EPIC-Slurm-Cluster/issues/new/choose">提交问题</a>
    </div>
  </div>
  <img src="{{ '/assets/img/peppa-home.png' | relative_url }}" alt="佩奇一家">
</div>

点击「进入集群」打开 Open OnDemand（OOD）。你在网页上提交作业，Slurm 负责分配计算资源。如果浏览器找不到主机名，请看[如何设置 hosts](user/01-quick-start.md#hosts)。

<a id="常用入口"></a>

## 今天想做什么？

<div class="epic-grid">
  <a href="{{ '/user/02-jobs.html' | relative_url }}">
    <strong>提交训练任务</strong>
    <span>从模板创建作业，修改脚本，查看运行结果。</span>
  </a>
  <a href="{{ '/user/04-shared-resources.html' | relative_url }}">
    <strong>选 GPU 和 CPU</strong>
    <span>比较共享 GPU 和整卡，按程序需要申请 CPU 核数。</span>
  </a>
  <a href="{{ '/user/03-queue.html' | relative_url }}">
    <strong>了解排队顺序</strong>
    <span>看看资源申请量、运行时限和近期用量怎样影响调度。</span>
  </a>
  <a href="{{ '/user/05-storage.html' | relative_url }}">
    <strong>存数据，配环境</strong>
    <span>给数据集和软件缓存选目录，了解哪些文件需要备份。</span>
  </a>
  <a href="{{ '/user/06-ssh-connect.html' | relative_url }}">
    <strong>用 VS Code 远程开发</strong>
    <span>配置 SSH 跳板，从自己的电脑打开计算节点上的项目。</span>
  </a>
  <a href="{{ '/user/07-cmd-access.html' | relative_url }}">
    <strong>打开网页终端</strong>
    <span>在控制节点上用 Slurm 命令查队列和作业记录。</span>
  </a>
</div>

第一次提交批处理作业？跟着[第一个批处理实验](user/first-batch.md)走一遍，看看作业号、日志和计算结果怎样对应。

## 常见故障

- [作业一直排队](troubleshooting/01-job-pending.md) · [刚启动就失败](troubleshooting/02-job-failed.md) · [JupyterLab 连不上](troubleshooting/03-interactive-app.md)
- [看不到 GPU](troubleshooting/04-gpu-visibility.md) · [磁盘空间不足](troubleshooting/05-disk-space.md) · [瞬间完成却没结果](troubleshooting/17-job-finishes-immediately.md) · [查看全部故障](troubleshooting/index.md)

还有问题？[提交 Issue](https://github.com/epic-hust/EPIC-Slurm-Cluster/issues/new/choose) 时，请写明目标主机、作业号和复现步骤。贴日志或截图前，先遮住密码、密钥和令牌。

<a id="按读者查找"></a>

## 文档与维护入口

- [快速入门](user/start.md)带你跑通第一个实验。[用户指南](user/index.md)介绍应用、脚本、数据和作业管理。
- [管理员指南](admin/index.md)介绍开通账户、部署授权和处理作业，也可以直接查[管理员命令](admin/commands.md)。
- [新增计算节点教程](developer/07-add-node-checklist.md)说明从联网到作业验收要完成哪些任务。每台机器的安装方式和待办见[各节点维护状态](developer/12-node-maintenance.md)。
- [系统运维](developer/operations.md)面向维护主机和服务的超级管理员。[开发者指南](developer/index.md)介绍仓库、Ansible 和交互应用开发。
- [术语与命令速查](other/reference.md)帮你读懂门户和 Slurm 输出。新任超级管理员可以从[部署指南](other/03-development-records.md)学会从空机搭建整套集群。
