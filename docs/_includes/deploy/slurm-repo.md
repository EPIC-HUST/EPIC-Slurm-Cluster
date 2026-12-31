<a id="slurm-repo"></a>

**Ubuntu 24.04**　添加 Ubuntu HPC 的 Slurm 25.11 软件源。Ubuntu 26.04 直接使用系统软件源，跳过这一步。

```bash
sudo apt update
sudo apt install software-properties-common
sudo add-apt-repository ppa:ubuntu-hpc/slurm-wlm-25.11
```
