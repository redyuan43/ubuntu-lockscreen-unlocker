#!/usr/bin/env bash
#
# 安装人脸识别解锁服务与桌面快捷入口
#

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICE_NAME="face-unlock"
SYSTEMD_DIR="$HOME/.config/systemd/user"
SERVICE_FILE="$SYSTEMD_DIR/$SERVICE_NAME.service"
APPLICATIONS_DIR="$HOME/.local/share/applications"
DESKTOP_ASSETS_DIR="$SCRIPT_DIR/assets/desktop"

echo "=== 安装人脸识别解锁服务 ==="

check_dependency() {
    if ! command -v "$1" >/dev/null 2>&1; then
        echo "错误: 需要安装 $1"
        echo "  Ubuntu: sudo apt install $2"
        return 1
    fi
}

echo "[1/6] 检查依赖..."
check_dependency python3 "python3"
check_dependency pip3 "python3-pip" || true
check_dependency zenity "zenity"
check_dependency notify-send "libnotify-bin"

echo "[2/6] 检查 Python 模块..."
pip3 show evdev >/dev/null 2>&1 || {
    echo "安装 evdev 模块..."
    pip3 install evdev --user || sudo pip3 install evdev
}

pip3 show keyring >/dev/null 2>&1 || {
    echo "安装 keyring 模块..."
    pip3 install keyring --user || sudo pip3 install keyring
}

pip3 show dbus-python >/dev/null 2>&1 || echo "提示: 安装 dbus-python 可获得更好的体验 (sudo apt install python3-dbus)"
pip3 show PyGObject >/dev/null 2>&1 || echo "提示: 安装 PyGObject 可获得更好的体验 (sudo apt install python3-gi)"

echo "[3/6] 检查 EMEET 项目..."
EMEET_PROJECT="/home/dgx/github/emeet-pixy-face-tracker"
if [[ ! -d "$EMEET_PROJECT" ]]; then
    echo "错误: EMEET 项目不存在: $EMEET_PROJECT"
    exit 1
fi

if [[ ! -f "$EMEET_PROJECT/.venv/bin/python" ]]; then
    echo "错误: EMEET 虚拟环境不存在"
    exit 1
fi

if [[ ! -f "$EMEET_PROJECT/var/face_gallery.json" ]]; then
    echo "警告: 人脸 gallery 不存在: $EMEET_PROJECT/var/face_gallery.json"
    echo "请先注册人脸，再启用服务。"
fi

echo "[4/6] 安装 systemd user service..."
mkdir -p "$SYSTEMD_DIR"

cat > "$SERVICE_FILE" <<EOF
[Unit]
Description=Face Unlock Daemon - 人脸识别自动解锁
After=graphical-session.target
PartOf=graphical-session.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 $SCRIPT_DIR/face_unlock_daemon.py
Restart=on-failure
RestartSec=10
TimeoutStopSec=10
Environment="DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/%U/bus"
Environment="PYTHONUNBUFFERED=1"
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=graphical-session.target
EOF

echo "[5/6] 安装桌面快捷入口..."
mkdir -p "$APPLICATIONS_DIR"

install_desktop_entry() {
    local template_name="$1"
    local target_name="$2"
    sed "s|__REPO_DIR__|$SCRIPT_DIR|g" "$DESKTOP_ASSETS_DIR/$template_name" > "$APPLICATIONS_DIR/$target_name"
}

install_desktop_entry "face-unlock-enable.desktop" "face-unlock-enable.desktop"
install_desktop_entry "face-unlock-disable.desktop" "face-unlock-disable.desktop"
install_desktop_entry "face-unlock-remove.desktop" "face-unlock-remove.desktop"

chmod +x "$SCRIPT_DIR/face_unlock_ctl.sh" "$SCRIPT_DIR/face_unlock_daemon.py" "$SCRIPT_DIR/uninstall_service.sh"

echo "[6/6] 重载服务与桌面数据库..."
systemctl --user daemon-reload
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPLICATIONS_DIR" >/dev/null 2>&1 || true
fi

echo ""
echo "=== 安装完成 ==="
echo "已安装桌面快捷入口:"
echo "  - Face Unlock 开启"
echo "  - Face Unlock 停止"
echo "  - Face Unlock 移除"
echo ""
echo "首次真正启用时，请从应用菜单运行 “Face Unlock 开启”。"
