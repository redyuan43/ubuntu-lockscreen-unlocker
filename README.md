# Ubuntu Lockscreen Unlocker

Ubuntu 锁屏后使用人脸识别自动输入密码解锁。

## 当前方案

- 锁屏时监听 GNOME ScreenSaver 的 dbus 事件
- 调用 EMEET PIXY 人脸识别 helper 持续识别目标用户
- 识别成功后，通过 `uinput` 虚拟键盘输入密码
- 密码默认保存在系统 `keyring`，不再写在仓库配置里
- 日常使用通过桌面快捷入口完成，不需要手动敲 `systemctl --user ...`

## 依赖

- Ubuntu 20.04+
- `python3`
- `python3-evdev`
- `zenity`
- `libnotify-bin`
- 已准备好的 EMEET PIXY 项目：
  - `/home/dgx/github/emeet-pixy-face-tracker`
  - `.venv`
  - `var/face_gallery.json`
  - `models/arcfaceresnet100-8.onnx`

## 安装

在仓库目录运行：

```bash
./install_service.sh
```

安装完成后，会在应用菜单中出现 3 个入口：

- `Face Unlock 开启`
- `Face Unlock 停止`
- `Face Unlock 移除`

## 日常使用

### 开启

从应用菜单运行 `Face Unlock 开启`：

- 如果 keyring 里还没有保存密码，会弹框要求输入并确认一次
- 随后会安装/刷新 user service
- 启用开机自启，并立即启动服务

### 停止

从应用菜单运行 `Face Unlock 停止`：

- 会停止服务
- 同时取消开机自启

### 移除

从应用菜单运行 `Face Unlock 移除`：

- 会停止并禁用服务
- 删除 user service 文件
- 删除桌面快捷入口
- 保留仓库目录
- 保留 keyring 中的密码

## systemd 说明

这是 `systemd --user` 服务。

这意味着：

- 你启用后，重启电脑并重新进入图形桌面后，服务会自动恢复
- 不需要每次都手动启动
- 它不是登录前的系统级服务，而是用户图形会话中的服务

## 手动调试

如果需要前台看日志：

```bash
systemctl --user stop face-unlock.service
python3 face_unlock_daemon.py --verbose
```

后台日志：

```bash
journalctl --user -u face-unlock.service -f
```

## 安全

- 默认使用 `keyring` 保存密码
- 不要把 `face_unlock_config.py` 改回明文密码模式，除非只是临时调试
- 解锁时密码通过临时文件传递给 root 脚本，执行后即删除

## 主要文件

- `face_unlock_daemon.py`: 主守护进程
- `face_unlock_recognizer.py`: 限时识别 helper
- `lockscreen_keyboard_full.py`: 锁屏输入脚本
- `face_unlock_ctl.sh`: 桌面快捷入口后端控制脚本
- `install_service.sh`: 安装 service 和桌面入口
- `uninstall_service.sh`: 卸载 service 和桌面入口
