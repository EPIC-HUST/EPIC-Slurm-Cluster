从 [Prometheus 下载页](https://prometheus.io/download/#node_exporter)下载 `node_exporter` 的 Linux amd64 压缩包。将 `X.Y.Z` 换成下载的版本号，在下载目录执行。

```bash
tar -xzf node_exporter-X.Y.Z.linux-amd64.tar.gz
sudo install node_exporter-X.Y.Z.linux-amd64/node_exporter /usr/local/bin/
node_exporter --version
```
