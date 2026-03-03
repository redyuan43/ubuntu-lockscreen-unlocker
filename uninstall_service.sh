#!/usr/bin/env bash
#
# 卸载人脸识别解锁服务与桌面快捷入口
#

set -euo pipefail

SERVICE_NAME="face-unlock"
SYSTEMD_DIR="$HOME/.config/systemd/user"
APPLICATIONS_DIR="$HOME/.local/share/applications"
SERVICE_FILE="$SYSTEMD_DIR/$SERVICE_NAME.service"

echo "=== 卸载人脸识别解锁服务 ==="

echo "[1/4] 停止并禁用服务..."
if systemctl --user is-active "$SERVICE_NAME" >/dev/null 2>&1; then
    systemctl --user stop "$SERVICE_NAME"
else
    echo "服务未运行"
fi

if systemctl --user is-enabled "$SERVICE_NAME" >/dev/null 2>&1; then
    systemctl --user disable "$SERVICE_NAME"
else
    echo "服务未启用"
fi

echo "[2/4] 删除 service 文件..."
if [[ -f "$SERVICE_FILE" ]]; then
    rm -f "$SERVICE_FILE"
    echo "已删除: $SERVICE_FILE"
else
    echo "service 文件不存在"
fi

echo "[3/4] 删除桌面快捷入口..."
rm -f \
    "$APPLICATIONS_DIR/face-unlock-enable.desktop" \
    "$APPLICATIONS_DIR/face-unlock-disable.desktop" \
    "$APPLICATIONS_DIR/face-unlock-remove.desktop"
echo "已清理快捷入口"

echo "[4/4] 重载服务与桌面数据库..."
systemctl --user daemon-reload
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPLICATIONS_DIR" >/dev/null 2>&1 || true
fi

echo ""
echo "=== 卸载完成 ==="
echo "仓库目录仍保留。系统 keyring 中的 face-unlock 密码也仍保留。"
