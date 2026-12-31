---
layout: default
title: IAPP 开发
parent: 修改集群配置和应用
grand_parent: 超级管理员
nav_order: 3
---

# IAPP 开发

交互应用的目录以 `IAPP_` 开头。表单提供资源选项，提交模板把选择转换为 Slurm 参数。

## 从表单追到作业

| 阶段 | 文件 | 要核对的内容 |
| --- | --- | --- |
| 找到应用 | `manifest.yml`、图标 | 应用名称、分类与图标是否对应 |
| 选择主机和资源 | `form.yml.erb` | 当前用户可选的分区，节点的 CPU、内存、GPU 上限 |
| 生成提交参数 | `submit.yml.erb` | 实际分区名、`--cpus-per-task`、`--mem`、`--time` 和 `--gres` |
| 准备运行环境 | `template/before.sh.erb` | 应用可执行路径、端口和配置文件 |
| 在计算节点启动 | `template/script.sh.erb` | 进程启动参数、用户工作目录、日志和连接信息 |
| 从门户连接 | `template/after.sh` 或相应 ERB、`view.html.erb` | 服务是否就绪，连接按钮和代理路径是否一致 |

上表以需要浏览器连接的应用为例。`IAPP_script` 提交脚本和数组参数，查看结果靠作业状态与日志。`LINK_grafana` 只是一个链接。`epic_users` 是[管理员专用的 Passenger 应用](06-superadmin.md#epic-user-ui)，不通过 Slurm 申请计算节点。

## 修改资源选项

1. 找到 `ansible/roles/ood_apps/templates/partitions.yml.j2`。它从主机变量、分区和用户授权生成 `/etc/ood/config/site.d/partitions.yml`。表单读取 `allowed_users`，显示友好名称，提交完整分区名。
2. 切换主机时按 `gpu_max` 和 `gpu_shards_per_gpu` 更新选项。在每卡四份的节点上，四分之一卡对应 `shard:1`。同样的请求在每卡两份的节点上代表半张卡。
3. 提交模板再校验一次所选主机允许的规格。选择 **No GPU** 时省略 GPU 参数。整卡与分片互斥，`extra_sbatch` 中的 `--gres`、`--gpus` 和 `-G` 会被拒绝。
4. 修改 Script 时，用 `cpus_per_task` 和 `array` 设置单个任务的 CPU 数和数组范围。

## 发布与验证

- **应用目录**在 `apps/`。要发布普通应用，核对 `ansible/inventory/group_vars/all/ood.yml` 中的 `ood_system_applications`。需要放到首页时，再查 `ood_dashboard_pinned_apps`。仓库里存在目录并不意味着已经发布。
- **运行时**装在计算节点。使用约定的系统路径或 PATH，安装和验收见[网页应用运行环境](07-add-node-checklist.md#7-ood-interactive-apps-运行时)。需要在每台节点预检的程序还要核对 `ood_compute_runtime_executables`。

按[发布应用](../other/01-lab-deployment.md)更新 OOD。打开修改过的表单，选择主机和资源并提交。用 `scontrol show job 作业号` 查看 `Partition` 和 `ReqTRES`，两项应与选择一致。
