# EPIC Slurm Cluster

通过 [Open OnDemand 网页门户](https://epic-cluster-controller-01:8443/)申请计算资源，Slurm 负责安排作业。第一次使用先打开[在线文档](https://epic-hust.github.io/EPIC-Slurm-Cluster/)。首次部署和新增节点教程里的共用命令会在文档站展开。

| 你要做什么 | 从哪里开始 |
| --- | --- |
| [一般用户](docs/user/index.md) | [第一次登录](docs/user/01-quick-start.md) → [提交作业和查看结果](docs/user/first-batch.md) → [跑一次 GPU 训练](docs/user/first-training.md) |
| [一般管理员](docs/admin/index.md) | [查找、新增、修改和停用用户](docs/admin/index.md) · [处理作业](docs/admin/jobs.md) |
| [超级管理员](docs/developer/operations.md) | [维护节点](docs/developer/05-operations.md) · [新增节点](https://epic-hust.github.io/EPIC-Slurm-Cluster/developer/07-add-node-checklist.html) · [部署集群](https://epic-hust.github.io/EPIC-Slurm-Cluster/other/03-development-records.html) |

## 常用入口

- 运行实验遇到问题，先按[看到的现象](docs/user/problems.md)查。管理员可以从[故障排查](docs/troubleshooting/index.md)找到对应服务。
- 增加机器时按[新增计算节点](https://epic-hust.github.io/EPIC-Slurm-Cluster/developer/07-add-node-checklist.html)操作。已有站点更新配置见[发布一次变更](docs/other/01-lab-deployment.md)。从空机建站另见[首次部署集群](https://epic-hust.github.io/EPIC-Slurm-Cluster/other/03-development-records.html)。
- 需要修改仓库时，先查[配置、模板和测试的位置](docs/developer/index.md)。[提交问题](https://github.com/epic-hust/EPIC-Slurm-Cluster/issues/new/choose)时请提供复现步骤和脱敏日志。
