```bash
sudo apt update
sudo apt install slurmd slurm-client slurm-wlm-basic-plugins munge
sudo install -d -o slurm -g slurm /var/log/slurm
sudo install -d /etc/slurm /var/lib/slurm/slurmd
sudo systemctl enable slurmd
slurmd -V
munge --version
```

`slurmd -V` 应显示 `slurm 25.11.x`。
