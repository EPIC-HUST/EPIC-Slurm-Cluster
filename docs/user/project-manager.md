---
layout: default
title: Project Manager 工作流
parent: 用户指南
nav_order: 5
---

# Project Manager 工作流

一次实验要先准备输入，再运行计算，最后评测结果时，可以把每一步做成一个 **Launcher**，再用 **Workflow** 规定顺序。下面先串起两个小作业。第一步写一个数，第二步把它乘以 2。每次运行都用独立的目录，方便核对结果。

<a id="create"></a>

## 1. 创建项目并上传文件

打开 **Project Manager → Create a new project**，填写名称，**Directory 留空**，点 **Save**。项目会放进 OOD 为你准备的共享目录，默认位置在这里。

```text
/srv/epic/ood/users/<用户名>/ondemand/data/sys/dashboard/projects
```

点项目名称，选择 **Open in files app**。在项目根目录准备下面两个 Bash 脚本。可以在本机用文本编辑器保存为 UTF-8、LF 换行的文件，再上传。创建项目时若选择了示例模板，也请在自己的副本中添加这两份脚本。

**prepare.sh** 在这次运行的目录里写入数字，未指定参数时使用 `21`。

```bash
#!/usr/bin/env bash
set -eu
out="$OOD_PROJECT_DIR/outputs/${OOD_WORKFLOW_SYNC_KEY:-manual}"
mkdir -p "$out"
printf '%s\n' "${NUMBER:-21}" > "$out/input.txt"
```

**double.sh** 从同一目录读取数字，把计算结果写进 `answer.txt`。

```bash
#!/usr/bin/env bash
set -eu
out="$OOD_PROJECT_DIR/outputs/${OOD_WORKFLOW_SYNC_KEY:-manual}"
read -r number < "$out/input.txt"
printf '%s\n' "$((number * 2))" > "$out/answer.txt"
```

共享目录适合脚本、小配置和少量输出。换成训练任务时，把大文件放到目标节点的 `/workspace`，并让使用这些文件的各步骤选同一台主机。
{: .pg-note }

<a id="launcher"></a>

## 2. 为每个脚本建一个 Launcher

1. 在项目中点 **New Launcher**，名称填 `Prepare`，保存后点 **Edit**。
2. 在 `cluster` 选 `epic`，`script` 选 `prepare.sh`。核对 **Account** 和 **Queue** 字段。若缺少相应字段，用 **Add new option** 补上。Queue 选你有权使用的分区。
3. 想从页面改变输入时，添加 **Environment Variable**，名称填 `NUMBER`，值填 `21`。脚本会从环境中读取这个值。
4. 保存后点 **Show**，检查记账账户、分区和运行时限。本例不用 GPU。用同样方法建立 `Double`，脚本选 `double.sh`，这一步无需添加 `NUMBER`。

想单独验证时，先打开 **Prepare → Show → Launch**，等这个作业成功后再运行 **Double**。单独启动时，两个脚本使用 `outputs/manual/`。打开 `answer.txt` 应能读到 `42`。重复单独启动会覆盖这份测试结果。

<a id="workflow"></a>

## 3. 串联并检查结果

1. 在两个 Launcher 中保存工作流要用的固定参数，尤其是分区、记账账户和脚本。点击 **New Workflow**，取名并保存。
2. 打开工作流，点 **Add Launcher** 分别加入 **Prepare** 和 **Double**。
3. 点 **Connect Launchers**，先选 **Prepare**，再选 **Double**，再次点击按钮退出连线模式。确认方向为 `Prepare → Double`。
4. 点 **Submit**。上游成功后，下游才开始运行。两步结束后，在项目的 `outputs/` 中找到本次新建的子目录，检查 `input.txt` 和 `answer.txt`。

同一次工作流中的两个脚本共享 `OOD_WORKFLOW_SYNC_KEY`。重新提交会产生新的值，所以不同运行的输出可以并排保留。若第二步没启动，先查第一步的[状态、退出码和日志](job-status.md)。

更详细的界面说明见 [Open OnDemand Project Manager 教程](https://osc.github.io/ood-documentation/latest/tutorials/tutorials-project-manager.html)。
