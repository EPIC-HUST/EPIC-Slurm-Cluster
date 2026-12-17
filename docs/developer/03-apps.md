---
layout: default
title: IAPP 开发
parent: 开发者指南
nav_order: 3
---

# IAPP 开发

在 JupyterLab 表单里选了 **Shared GPU (1/4)**，Slurm 最终应该收到什么？沿着这次提交查看 `apps/IAPP_jupyter/`，就能找到资源选项从网页到计算节点的每一步。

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
4. 检查其他应用是否也有同一字段。Script 表单区分每项任务的 CPU 和 GPU，用到了 `cpus_per_task` 和 `array`。不要只在 JupyterLab 中改一次就假定所有表单都会跟着变。

网页筛选帮助用户选择。最终能否提交，仍由 Slurm 的关联和资源策略决定。需要连接会话的交互应用最多申请 32 小时。Script 按批处理作业设置时限，最长 336 小时。
{: .pg-note }

## 发布前确认

- **应用目录**在 `apps/`。要发布普通应用，核对 `ansible/inventory/group_vars/all/ood.yml` 中的 `ood_system_applications`。需要放到首页时，再查 `ood_dashboard_pinned_apps`。仓库里存在目录并不意味着已经发布。
- **运行时**装在计算节点。使用约定的系统路径或 PATH，安装和验收见[计算节点环境](08-compute-node-environment.md)。需要在每台节点预检的程序还要核对 `ood_compute_runtime_executables`。
- **文件位置**要区分 OOD 的小型共享会话目录和目标主机上的工作目录。会话配置、连接信息用于启动和代理，数据集与训练结果留在用户指定的工作目录。错误输出不要包含令牌或连接密码。

由超级管理员按[部署流程](../other/01-lab-deployment.md)检查 `playbooks/ood.yml` 的影响范围。角色把应用发布到 `/opt/ood_apps/epic/`，再链接到 `/var/www/ood/apps/sys/`。应用文件或链接变化可能触发所有用户的 PUN 重启，发布前需评估对现有会话的影响。

## 从用户入口验收

用有目标分区权限的测试账户打开表单，切换主机并核对选项。先提交一个短的无 GPU 任务，连接后验证工作目录。涉及 GPU 变更时再核对[作业实际分配](../user/04-shared-resources.md#检查分配结果)。测试结束后释放资源。

再验证一个错误选项，例如在附加参数中重复申请 GPU。页面应报告冲突，并且没有新增作业。若已分配资源但连接失败，按[交互应用连接故障](../troubleshooting/03-interactive-app.md)检查启动日志和会话目录。把使用到的字段、预期结果和失败提示同步到[交互应用指南](../user/interactive-apps.md)。
