#!/bin/bash
# 锁屏解锁测试脚本 - 完整流程版本
# 支持: Enter唤醒 -> 输入密码 -> Enter提交

if [ $# -eq 0 ]; then
    echo "用法: $0 \"你的密码\" [延时秒数]"
    echo "示例: $0 \"password123\" 20"
    echo ""
    echo "测试步骤:"
    echo "1. 运行此脚本"
    echo "2. 在指定秒数内锁屏 (按 Super+L)"
    echo "3. 等待程序自动: Enter -> 输入密码 -> Enter"
    exit 1
fi

PASSWORD="$1"
DELAY="${2:-20}"

echo "=========================================="
echo "锁屏解锁测试 - 完整流程"
echo "=========================================="
echo ""
echo "密码: $PASSWORD"
echo "将在 ${DELAY} 秒后执行:"
echo "  1. 按 Enter 唤醒"
echo "  2. 等待 1 秒"
echo "  3. 输入密码"
echo "  4. 按 Enter 提交"
echo ""
echo "请立即锁屏！方法:"
echo "  - 按 Super+L (Windows键+L)"
echo "  - 或点击右上角菜单 -> 锁屏"
echo ""

# 倒计时
for i in $(seq $DELAY -1 1); do
    echo -ne "\r[*] 还有 $i 秒... "
    sleep 1
done
echo -e "\r[*] 开始执行解锁流程...     "
echo ""

# 执行完整流程
sudo python3 /home/dgx/lockscreen_keyboard_full.py "$PASSWORD" --start-delay 0.5

echo ""
echo "[+] 流程执行完成！"
echo "[*] 如果密码正确，屏幕应该已解锁"
