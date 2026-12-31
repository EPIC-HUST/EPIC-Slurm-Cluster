<a id="miniconda"></a>

### 安装 Miniconda

**计算节点 · administrator 手动执行**　按 OOD 作业模板约定，将 Miniconda 安装到 `/usr/local/miniconda3`。已安装到该路径的节点跳过下载和安装。Ansible 只准备工作目录和缓存路径，项目环境由用户自行创建。

```bash
curl -fL https://repo.anaconda.com/miniconda/Miniconda3-py312_26.10.0-0-Linux-x86_64.sh -o miniconda.sh &&
  echo '51e619f0facac44e9c51a5dff6c93d28724addbddf45564a02868af93fe33a67  miniconda.sh' | sha256sum -c - &&
  sudo bash miniconda.sh -b -p /usr/local/miniconda3
```

为所有用户启用 `conda` 命令并在当前终端验证。以后通过 SSH 登录时自动加载命令，默认不激活 `base` 环境。

```bash
test -e /etc/profile.d/conda.sh || sudo ln -s /usr/local/miniconda3/etc/profile.d/conda.sh /etc/profile.d/conda.sh
source /etc/profile.d/conda.sh
conda --version
conda info --base
```

最后一行应输出 `/usr/local/miniconda3`。Slurm 脚本中先执行 `source /usr/local/miniconda3/etc/profile.d/conda.sh`，再激活项目环境。
