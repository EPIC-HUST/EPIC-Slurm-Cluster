**控制节点**　只对设置了 `workspace_enabled: true` 的计算节点检查。上一步的 `users.yml` 在用户组同步完成后自动运行 `workspace`，汇总会显示用户数、组数和目录变更数。无需手工创建组目录。

**计算节点 · administrator**　把 `alice` 和 `EPIC-RL` 换成清单中的启用账号和项目组。

```bash
findmnt -M /workspace -o TARGET,SOURCE,FSTYPE,OPTIONS
stat -c '%a %U:%G %n' /workspace/{users,groups}
sudo stat -c '%a %U:%G %n' /workspace/users/alice/{projects,envs,.cache/pip,.cache/conda/pkgs} \
  /workspace/groups/EPIC-RL/{datasets,models} /workspace/shared/{wheels,conda/pkgs}
```

`users` 和 `groups` 应为 `755 root:root`，所有人可列出用户名和组名。个人目录初始为 `700 alice:alice`，组内目录为 `3770 root:EPIC-RL`，公共包目录为 `755 root:root`。工作盘未挂载时先修复挂载，再重跑上一步的用户剧本。

用户首次启动 Jupyter 可填 `/workspace/users/alice/projects`。项目文件由本人同步到该节点。Ansible 不安装 Miniconda，不创建实验环境，也不下载公共包。
