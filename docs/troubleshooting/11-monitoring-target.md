---
layout: default
title: Prometheus target 或 exporter 下线
parent: 故障排查
grand_parent: 超级管理员
nav_order: 11
---

# Prometheus target 或 exporter 下线

在 Prometheus 的 **Targets** 页面打开状态为 `DOWN` 的目标，读取 `Last Error`。

## 先看受影响的范围

| 观察结果 | 排查方向 |
| --- | --- |
| 目标是 `UP`，只有个别图表空白 | 检查 Grafana 的时间范围、主机筛选、数据源和具体指标是否仍有样本。 |
| 目标不在列表里 | 对照 inventory 主机组和实际生效的 Prometheus 抓取配置。GPU 指标只为 `gpu_nodes` 生成目标。 |
| 同一主机的多个目标都超时 | 从 Prometheus 所在主机核对目标主机名解析、网络和访问策略。 |
| 只有一个端点拒绝连接或返回错误 | 请超级管理员在对应主机核对监听端口、服务状态和日志。 |

## 根据目标找服务

按目标的 `job` 名找到对应服务。

| job | 端口 | 对应组件 |
| --- | ---: | --- |
| `node` | 9100 | `node_exporter.service` |
| `dcgm` | 9400 | `nvidia-dcgm-exporter.service` |
| `nvitop` | 5050 | `nvitop-exporter.service` |
| `open-ondemand` | 9301 | OOD 主机上的指标端点 |
| `slurm-jobs`、`slurm-nodes`、`slurm-partitions`、`slurm-scheduler` | 6817 | 控制节点上的 Slurm 指标端点，按抓取路径分别排查 |

例如，只有 `dcgm` 下线时，在相应 GPU 主机上检查以下两项。其他 exporter 请换成表里的服务名。

```bash
systemctl status nvidia-dcgm-exporter.service --no-pager
sudo journalctl -u nvidia-dcgm-exporter.service --since today --no-pager
```

修复后等下一轮抓取，目标应恢复为 `UP`。
