在受控计算节点创建或编辑 SSH 登录会话的设备白名单。

```bash
sudo install -d /etc/systemd/system/user.slice.d
sudoedit /etc/systemd/system/user.slice.d/no-gpu.conf
```

这份白名单用于限制登录会话直接使用物理 GPU，同时保留磁盘维护和本地 BMC 管理能力。规则对整个 `user.slice` 生效，设备文件的属主和权限仍然有效。不要用 `char-*` 放行全部字符设备，否则物理 GPU 也会被放行。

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

# 本地 BMC 管理（有 /dev/ipmi0 的节点）
DeviceAllow=/dev/ipmi0 rw

# NVIDIA 控制设备
DeviceAllow=/dev/nvidiactl rwm
DeviceAllow=/dev/nvidia-uvm rwm
DeviceAllow=/dev/nvidia-uvm-tools rwm

# 终端及 SSH
DeviceAllow=/dev/tty rwm
DeviceAllow=/dev/ptmx rwm
DeviceAllow=char-pts rwm
```

没有本地 IPMI 设备的节点可省略 `/dev/ipmi0` 这一行。保存后重新加载配置，**不要重启 `user.slice`**，以免断开 SSH。用 `administrator` 检查生效的规则，并只读检查独立的 ext4 卷。下例以 `/home` 为例。

```bash
sudo systemctl daemon-reload
systemctl show user.slice -p DevicePolicy -p DeviceAllow
sudo tune2fs -l "$(findmnt -n -o SOURCE -t ext4 -M /home)"
```

应能读到文件系统信息。有本地 IPMI 设备且已安装 `ipmitool` 时，执行 `sudo ipmitool -I open mc info`，应能读到 BMC 固件版本。普通用户通过 SSH 登录后仍应无法直接使用物理 GPU。
