<a id="gpu-driver"></a>

### 安装显卡驱动

在新机上安装 Ubuntu 推荐的计算用驱动。

```bash
sudo apt install ubuntu-drivers-common
sudo ubuntu-drivers install --gpgpu
```

若驱动包没有安装 `nvidia-smi`，请安装相同分支的工具包。例如 `595-server` 对应 `sudo apt install nvidia-utils-595-server`。

执行 `sudo reboot` 重启。重新登录后查看显卡型号和驱动版本。

```bash
nvidia-smi
```

<a id="cuda-toolkit"></a>

### 安装 CUDA 工具包

在 [NVIDIA 官网](https://developer.nvidia.com/cuda-downloads)选择与计算节点匹配的系统和架构，按页面说明安装 CUDA Toolkit。

安装后，在计算节点上为所有用户配置 `PATH`。以下以 CUDA 13.5 为例，按实际安装路径修改。

```bash
echo 'export PATH=/usr/local/cuda-13.5/bin:$PATH' | sudo tee /etc/profile.d/cuda.sh
source /etc/profile.d/cuda.sh
```

查看 CUDA Toolkit 版本。

```bash
nvcc --version
```
