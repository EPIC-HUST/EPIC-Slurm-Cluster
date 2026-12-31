```bash
sudo apt update
sudo apt install openssh-server python3 python3-yaml acl quota ca-certificates curl rsync build-essential
sudo systemctl enable --now ssh
sudo timedatectl set-timezone Asia/Shanghai
sudo timedatectl set-ntp true
systemctl is-active ssh
timedatectl show -p NTPSynchronized
```

SSH 应显示 `active`，时间同步应显示 `NTPSynchronized=yes`。
