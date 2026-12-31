在新机上安装网页应用依赖。将各命令中的 `X.Y.Z` 换成对应程序的版本号。

```bash
sudo apt install nfs-common openssl jq curl python3-venv ttyd
```

**JupyterLab 和 TensorBoard**

```bash
sudo python3 -m venv /opt/jupyterlab
sudo /opt/jupyterlab/bin/pip install jupyterlab==X.Y.Z
sudo python3 -m venv /opt/tensorboard
sudo /opt/tensorboard/bin/pip install tensorboard==X.Y.Z
```

**Code Server**

```bash
curl -fsSL https://code-server.dev/install.sh -o code-server-install.sh
sudo sh code-server-install.sh --method=standalone --prefix=/usr/local --version X.Y.Z
```

<a id="runtime-check"></a>

**确认安装版本**

```bash
/usr/local/bin/code-server --version
/usr/bin/ttyd --version
/opt/jupyterlab/bin/jupyter-lab --version
/opt/tensorboard/bin/tensorboard --version
```

四个程序都应输出版本号。
