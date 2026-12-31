在受控计算节点创建或编辑 SSH 登录会话的设备白名单。

```bash
sudo install -d /etc/systemd/system/user.slice.d
sudoedit /etc/systemd/system/user.slice.d/no-gpu.conf
```

推荐配置如下。`block-* rw` 对整个 `user.slice` 生效，块设备仍受设备文件权限限制。白名单保留 NVIDIA 控制设备，未放行 `/dev/nvidia0` 等物理 GPU。

```ini
[Slice]
DevicePolicy=closed

# 基础字符设备
DeviceAllow=/dev/null rwm
DeviceAllow=/dev/zero rwm
DeviceAllow=/dev/full rwm
DeviceAllow=/dev/random rwm
DeviceAllow=/dev/urandom rwm

# 常见用户态工具
DeviceAllow=char-mem r
DeviceAllow=char-cpu/* r
DeviceAllow=/dev/fuse rwm

# 块设备及磁盘维护
DeviceAllow=block-* rw

# NVIDIA 控制设备
DeviceAllow=/dev/nvidiactl rwm
DeviceAllow=/dev/nvidia-uvm rwm
DeviceAllow=/dev/nvidia-uvm-tools rwm

# 终端及 SSH
DeviceAllow=/dev/tty rwm
DeviceAllow=/dev/ptmx rwm
DeviceAllow=char-pts rwm
```

保存后重新加载配置，用 `administrator` 在 SSH 会话中只读检查磁盘访问。以下以独立的 ext4 挂载点 `/home` 为例，按实际情况替换挂载点。不要重启 `user.slice`，以免断开 SSH。

```bash
sudo systemctl daemon-reload
sudo tune2fs -l "$(findmnt -n -o SOURCE -t ext4 -M /home)"
```

应能读到文件系统信息。普通用户通过 SSH 登录后仍应无法直接使用物理 GPU。
