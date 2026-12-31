```bash
sudo groupadd --system --gid 981 slurm
sudo useradd --system --uid 980 --gid slurm --home-dir /var/lib/slurm --shell /usr/sbin/nologin slurm
id slurm
```
