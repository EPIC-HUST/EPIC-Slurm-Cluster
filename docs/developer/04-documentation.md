---
layout: default
title: 文档维护
parent: 开发者指南
nav_order: 4
---

# 文档维护

## 选择栏目

先想好读者手上有什么、做完后能看到什么。例如「登录后跑一个短作业」要从打开门户写到找到结果。「作业已经结束，为什么没有结果」则要从作业号、状态和日志写起。

| 读者要完成的事 | 栏目 |
| --- | --- |
| 第一次跑通一个短实验 | [快速入门](../user/start.md) |
| 选择工具、资源或存储，提交和跟踪任务 | [用户指南](../user/index.md) |
| 维护账户、部署用户授权、管理作业 | [管理员指南](../admin/index.md) |
| 接入主机、维护服务、执行基础设施变更 | [系统运维](operations.md) |
| 修改仓库、应用和文档 | [开发者指南](index.md) |
| 根据现象和报错判断下一步 | [故障排查](../troubleshooting/index.md) |
| 查术语与命令、部署准备或历史记录 | [附录](../other/index.md) |

同一项规则只在负责解释它的页面维护细节。教程给出当下需要的选择，再链接到完整说明。设计和实施记录保留在 `docs/superpowers/plans/` 和 `docs/superpowers/specs/`，这两个目录不发布到站点。请在[历史索引](../other/03-development-records.md)说明旧资料的现行去向。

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

## 提交前检查

1. 设置 `layout: default`、`title`、`parent` 和 `nav_order`。`parent` 要与父页的 `title` 完全一致。在对应栏目入口补上链接，并检查手机菜单。
2. 正文使用仓库相对路径。拆分文章时保留旧页面，把旧章节锚点指到对应的导读。OOD 帮助菜单和公告也会直接链接到文档。
3. 检查命令在哪台主机执行、需要什么身份、怎样判断结果。分开写只读检查与会改变系统状态的操作。公开示例使用虚构用户名，删去口令、密钥、Vault 内容和内部临时状态。
4. 运行 `git diff --check` 并构建站点，核对链接、搜索和明暗模式下的代码与表格。涉及行为或身份变更时，补上[相应测试](01-repository.md#本地验证)。
5. 按页面步骤走一遍。用真实作业、IAPP 或页面访问确认线上效果。只能完成本地检查时，在变更说明里写明哪些步骤尚未实际运行。
