两条命令都应显示 `STATUS: Success`，说明控制节点和计算节点能互相识别 MUNGE 凭证。

```bash
munge -n | ssh administrator@epic-cluster-compute-example-01 unmunge
ssh administrator@epic-cluster-compute-example-01 munge -n | unmunge
```
