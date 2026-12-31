**控制节点**　只对设置了 `workspace_enabled: true` 的计算节点检查。上一步的 `users.yml` 在用户组同步完成后自动运行 `workspace`，汇总会显示用户数、组数和目录变更数。无需手工创建组目录。

**计算节点 · administrator**　把 `alice` 和 `EPIC-RL` 换成清单中的启用账号和项目组。

```bash
findmnt -M /workspace -o TARGET,SOURCE,FSTYPE,OPTIONS
stat -c '%a %U:%G %n' /workspace /workspace/{users,groups}
sudo stat -c '%a %U:%G %n' /workspace/users/alice/{projects,envs,.cache/pip,.cache/conda/pkgs} \
  /workspace/groups/EPIC-RL/{datasets,models} /workspace/shared/wheels
```

`/workspace`、`users`、`groups` 和 `shared/wheels` 应为 `755 root:root`。个人目录初始为 `700 alice:alice`，组内目录为 `3770 root:EPIC-RL`。工作盘未挂载时先修复挂载，再重跑上一步的用户剧本。

**仅启用 `workspace_shared_cache_enabled: true` 时**，检查缓存组和两个目录的默认权限。

```bash
id -nG alice
sudo stat -c '%a %U:%G %n' /workspace/shared/{pip,conda/pkgs}
sudo getfacl -cp /workspace/shared/{pip,conda/pkgs}
sudo readlink /workspace/shared/conda/by-user/root
sudo -H /usr/local/miniconda3/bin/python -I -m pip cache dir
```

启用账号应属于 `epic-workspace-cache` 组。两个目录都应为 `2770 root:epic-workspace-cache`，默认 ACL 包含 `default:group::rwx` 和 `default:other::---`。最后两行应分别显示 root 的私有路径 `/root/.conda/pkgs` 和 `/root/.cache/pip`。

**计算节点 · 普通用户**　共享缓存启用后，重新登录以取得组权限并检查实际配置，无需加载工作盘脚本。

```bash
/usr/local/miniconda3/bin/python -m pip cache dir
conda config --show envs_dirs pkgs_dirs always_copy
readlink -f "/workspace/shared/conda/by-user/$USER"
```

无个人配置覆盖时，pip 应使用 `/workspace/shared/pip`，Conda 的 `envs_dirs` 首选 `/workspace/users/$USER/envs`，`pkgs_dirs` 首选本人的 `by-user` 入口，`always_copy` 为真。最后一行应输出 `/workspace/shared/conda/pkgs`。

用户首次启动 Jupyter 可填 `/workspace/users/alice/projects`。项目文件由本人同步到该节点。Ansible 不安装 Miniconda，不创建实验环境，也不下载公共包。
