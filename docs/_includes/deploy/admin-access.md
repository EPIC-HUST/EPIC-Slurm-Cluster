**控制节点**　首次登录新机。

```bash
sudo ssh administrator@epic-cluster-compute-example-01
```

首次连接时确认主机指纹，输入 `yes`，再输入新机的 `administrator` 密码。登录后执行 `exit` 返回控制节点。

**控制节点**　配置免密登录和免密 `sudo`。

```bash
sudo ansible-playbook playbooks/bootstrap.yml --limit epic-cluster-compute-example-01 -kK
```

`SSH password` 输入新机的 `administrator` 密码。`BECOME password` 输入新机的 `sudo` 密码，两者相同就直接回车。

汇总应显示 `failed=0`、`unreachable=0`。
