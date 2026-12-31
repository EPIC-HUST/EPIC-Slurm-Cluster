---
layout: default
title: Project Manager 工作流
parent: 一般用户
nav_order: 6
---

# Project Manager 工作流

用两个脚本演示工作流。第一个写入数字，第二个把它乘以 2。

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

<a id="launcher"></a>

## 2. 为每个脚本建一个 Launcher

1. 在项目中点 **New Launcher**，名称填 `Prepare`，保存后点 **Edit**。
2. 在 `cluster` 选 `epic`，`script` 选 `prepare.sh`。核对 **Account** 和 **Queue** 字段。若缺少相应字段，用 **Add new option** 补上。Queue 选你有权使用的分区。
3. 想从页面改变输入时，添加 **Environment Variable**，名称填 `NUMBER`，值填 `21`。脚本会从环境中读取这个值。
4. 在 **Show** 中填写记账账户、分区和时限，选择无 GPU。用相同方法建立 `Double`，脚本选 `double.sh`，省略 `NUMBER`。

<a id="workflow"></a>

## 3. 串联并检查结果

1. 在两个 Launcher 中保存工作流要用的固定参数，尤其是分区、记账账户和脚本。点击 **New Workflow**，取名并保存。
2. 打开工作流，点 **Add Launcher** 分别加入 **Prepare** 和 **Double**。
3. 点 **Connect Launchers**，先选 **Prepare**，再选 **Double**，再次点击按钮退出连线模式。确认方向为 `Prepare → Double`。
4. 点 **Submit**。使用默认值 `21` 时，项目 `outputs/` 下本次运行的 `answer.txt` 应写入 `42`。

要把结果带回本机，在 **Open in files app** 里打开刚才的子目录，选中 `answer.txt`，点击 **Download**。

每次运行按 `OOD_WORKFLOW_SYNC_KEY` 分目录保存结果。
