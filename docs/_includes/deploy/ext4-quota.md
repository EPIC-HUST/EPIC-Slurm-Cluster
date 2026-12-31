**已安装的系统**　先备份重要数据。已有作业或登录会话时先安排维护，暂停接收新作业，等作业结束、用户退出。确认有本地或 BMC 控制台可用。不要在 SSH 会话里卸载 `/home`。

用 `lsblk -f` 记下每个目标挂载点的**文件系统 UUID**。LVM 选挂载文件系统的逻辑卷，RAID 选阵列上的文件系统。下文的 `卷UUID` 每次只替换成一个卷的值。

**正常系统**　检查 `/etc/fstab`。仅在目标行第四列追加 `usrquota`，例如将 `defaults` 改为 `defaults,usrquota`。保留原设备名、其他选项和最后两列，不要另加重复挂载项。

```bash
sudo cp -a /etc/fstab /etc/fstab.before-quota
sudoedit /etc/fstab
sudo findmnt --verify
```

如有错误先修正，必要时从备份恢复。修改挂载选项不会给旧卷创建配额元数据。

**Ubuntu Live 或救援环境**　启动后重新核对 UUID。下列检查只针对 ext4。确认 `lsblk` 中该卷没有挂载点，`findmnt` 也没有返回挂载记录。设备不存在、已挂载、无法读取或已有旧式 `aquota.user` 文件时先停下，查清原因。

```bash
lsblk -o NAME,FSTYPE,UUID,MOUNTPOINTS
findmnt --source /dev/disk/by-uuid/卷UUID
sudo env LC_ALL=C tune2fs -l /dev/disk/by-uuid/卷UUID | grep -E 'Filesystem features|User quota inode'
```

`Filesystem features` 已含 `quota` 且有非零的 `User quota inode` 时跳过下面两条命令。仅对缺少该特性或用户配额 inode 的**未挂载**卷执行。已有数据也不需要格式化。

```bash
sudo e2fsck -f /dev/disk/by-uuid/卷UUID &&
  sudo tune2fs -O quota -Q usrquota /dev/disk/by-uuid/卷UUID
```

若检查修复了错误，先复核结果并重新检查，确认通过后再启用。再用上面的 `tune2fs -l` 确认两项都已具备。对每个目标卷分别完成后启动正常系统。
