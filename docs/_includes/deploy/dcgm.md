**新机**　将下面两处 `镜像地址` 换成上一步选定的完整镜像地址。

```bash
sudo docker pull 镜像地址
sudo docker tag 镜像地址 nvcr.io/nvidia/k8s/dcgm-exporter:latest
sudo docker run --rm --gpus all --entrypoint nvidia-smi nvcr.io/nvidia/k8s/dcgm-exporter:latest -L
```

容器应列出新机上的全部 GPU。
