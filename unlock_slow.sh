#!/bin/bash
# 超慢速解锁版本（确保每个字符都被接收）

PASSWORD="${1:-dgxspark}"
DELAY="${2:-20}"

echo "密码: $PASSWORD"
echo "${DELAY}秒后开始..."

for i in $(seq $DELAY -1 1); do
    echo -ne "\r倒计时: $i 秒"
    sleep 1
done
echo ""

# 步骤1: 唤醒
echo "[*] 唤醒..."
sudo python3 -c "
from evdev import UInput, ecodes as e
import time
cap = {e.EV_KEY: [e.KEY_ENTER]}
ui = UInput(events=cap, name='WakeKB')
time.sleep(0.5)
ui.write(e.EV_KEY, e.KEY_ENTER, 1)
ui.syn()
time.sleep(0.1)
ui.write(e.EV_KEY, e.KEY_ENTER, 0)
ui.syn()
time.sleep(0.5)
ui.close()
"

echo "[*] 等待1秒..."
sleep 1

# 步骤2: 逐个字符输入（超慢速）
echo "[*] 输入密码（超慢速）..."
sudo python3 -c "
from evdev import UInput, ecodes as e
import time

KEY_MAP = {
    'd': e.KEY_D, 'g': e.KEY_G, 'x': e.KEY_X,
    's': e.KEY_S, 'p': e.KEY_P, 'a': e.KEY_A,
    'r': e.KEY_R, 'k': e.KEY_K,
}

cap = {e.EV_KEY: list(KEY_MAP.values())}
ui = UInput(events=cap, name='TypeKB')
time.sleep(0.5)

password = '$PASSWORD'
for char in password:
    if char in KEY_MAP:
        code = KEY_MAP[char]
        print(f'  输入: {char}')
        ui.write(e.EV_KEY, code, 1)
        ui.syn()
        time.sleep(0.1)
        ui.write(e.EV_KEY, code, 0)
        ui.syn()
        time.sleep(0.2)  # 字符间延迟200ms

ui.close()
"

echo "[*] 等待0.5秒..."
sleep 0.5

# 步骤3: 提交
echo "[*] 提交..."
sudo python3 -c "
from evdev import UInput, ecodes as e
import time
cap = {e.EV_KEY: [e.KEY_ENTER]}
ui = UInput(events=cap, name='SubmitKB')
time.sleep(0.5)
ui.write(e.EV_KEY, e.KEY_ENTER, 1)
ui.syn()
time.sleep(0.1)
ui.write(e.EV_KEY, e.KEY_ENTER, 0)
ui.syn()
time.sleep(0.5)
ui.close()
"

echo "[+] 完成!"
