---
layout: default
title: 文档维护
parent: 修改集群配置和应用
grand_parent: 超级管理员
nav_order: 4
---

# 文档维护

## 选择栏目

| 读者要完成的事 | 栏目 |
| --- | --- |
| 登录、提交实验、选资源、管理文件和查看结果 | [一般用户](../user/index.md) |
| 查找、新增、修改、停用用户和核对授权 | [一般管理员](../admin/index.md) |
| 接管集群、维护机器、发布配置、部署或修复底层服务 | [超级管理员](operations.md) |

## 写操作步骤

每节只写一个目标。标明在哪台机器操作，给出直接执行的命令和成功标志。排错步骤写在[故障排查](../troubleshooting/index.md)。

按管理员在终端里手动操作的方式写。能直接运行的命令就直接写，省去函数、交互式读变量和无关检查。主机名、版本号用示例说明替换位置。保留限定操作范围、设置权限和指定配置所需的参数。

例如，设置计算节点主机名只需两步。

1. 在新机执行 `sudo hostnamectl set-hostname epic-cluster-compute-example-01`。
2. 运行 `hostname -s`，输出应为 `epic-cluster-compute-example-01`。

首次部署和新增节点各自按执行顺序写完。两处相同的命令只在 `docs/_includes/deploy/` 维护一份，由 Jekyll 展开到对应步骤。共用段落标清执行机器，避免让读者在两份教程间切换。

## 维护主题与页面

站点使用 Just the Docs。以下路径都相对于 `docs/`。

- `_config.yml` 指定主题版本。`_sass/custom/setup.scss` 设置正文宽度、字体等变量，`_sass/custom/custom.scss` 定义页面样式。
- `_includes/header_custom.html` 放置深色模式按钮，`assets/js/epic-theme.js` 切换并记住主题，也让搜索索引保留汉字。升级主题后，检查中文页面名和英文命令能否搜到。
- 新建技术页时，把文件放进对应栏目目录，按同栏页面填写 YAML 页头，正文以 `# 标题` 开头。`_includes/head_custom.html` 按目录给第一个一级标题配贴纸。例如 `developer/` 使用 `assets/img/peppa-developer.png`。页面自带横幅或浮动插图时，主题会跳过贴纸。

### 给段落加提示

在段落的下一行写样式名，中间不留空行。`.pg-note` 用于补充说明，`.pg-tip` 用于技巧，`.pg-warn` 和 `.pg-danger` 分别用于提醒和高风险操作。

```markdown
关闭浏览器不会取消正在运行的作业。
{: .pg-note }
```

### 保留命令中的双花括号

Jekyll 会先用 Liquid 解析页面，再渲染 Markdown。Docker 或 Ansible 示例含有双花括号时，在代码块前后各加一行 `{{ '{%' }} raw %}` 和 `{{ '{%' }} endraw %}`。例如，下面的命令应保留查询镜像摘要的模板表达式。

{% raw %}
```bash
docker image inspect --format='{{index .RepoDigests 0}}' nvcr.io/nvidia/k8s/dcgm-exporter:latest
```
{% endraw %}

## 发布页面

沿用同栏页面的 `layout`、`parent` 和 `nav_order`，正文使用相对链接。移动页面时通过 `redirect_from` 保留旧入口。构建站点后，从导航打开新页面，确认链接和命令块显示正确。
