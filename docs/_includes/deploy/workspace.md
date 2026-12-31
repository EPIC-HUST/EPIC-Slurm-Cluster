**控制节点**　只对设置了 `workspace_enabled: true` 的计算节点检查。上一步的 `users.yml` 在用户组同步完成后自动运行 `workspace`，汇总会显示用户数、组数和目录变更数。无需手工创建组目录。

**计算节点 · administrator**　把 `alice` 和 `EPIC-RL` 换成清单中的启用账号和项目组。

```bash
findmnt -M /workspace -o TARGET,SOURCE,FSTYPE,OPTIONS
stat -c '%a %U:%G %n' /workspace/{users,groups}
sudo stat -c '%a %U:%G %n' /workspace/users/alice/{projects,envs,.cache/pip,.cache/conda/pkgs} \
  /workspace/groups/EPIC-RL/{datasets,models} /workspace/shared/wheels
```

`users`、`groups` 和 `shared/wheels` 应为 `755 root:root`。个人目录初始为 `700 alice:alice`，组内目录为 `3770 root:EPIC-RL`。工作盘未挂载时先修复挂载，再重跑上一步的用户剧本。

**仅启用 `workspace_shared_cache_enabled: true` 时**，检查缓存组和两个目录的默认权限。

```bash
id -nG alice
sudo stat -c '%a %U:%G %n' /workspace/shared/{pip,conda/pkgs}
sudo getfacl -cp /workspace/shared/{pip,conda/pkgs}
```

启用账号应属于 `epic-workspace-cache` 组。两个目录都应为 `2770 root:epic-workspace-cache`，默认 ACL 包含 `default:group::rwx` 和 `default:other::---`。用户需重新登录才能取得新组权限。

用户首次启动 Jupyter 可填 `/workspace/users/alice/projects`。项目文件由本人同步到该节点。Ansible 不安装 Miniconda，不创建实验环境，也不下载公共包。
