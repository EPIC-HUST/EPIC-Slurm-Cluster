<a id="nvitop"></a>

### 安装 nvitop-exporter

将 `X.Y.Z` 换成选定的 [nvitop-exporter](https://pypi.org/project/nvitop-exporter/) 版本号。最后一条命令应显示帮助信息。

```bash
sudo apt install python3-venv jq
sudo python3 -m venv /opt/nvitop-exporter
sudo /opt/nvitop-exporter/bin/pip install nvitop-exporter==X.Y.Z
/opt/nvitop-exporter/bin/nvitop-exporter --help
```
