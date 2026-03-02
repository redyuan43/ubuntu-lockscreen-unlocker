#!/usr/bin/env python3
"""
Ubuntu 锁屏界面虚拟键盘输入程序 - 完整流程版本
支持：Enter唤醒 -> 输入密码 -> Enter提交
"""

import sys
import time
import argparse
from evdev import UInput, ecodes as e

# 按键映射（简化版）
KEY_MAPPING = {
    'a': e.KEY_A, 'b': e.KEY_B, 'c': e.KEY_C, 'd': e.KEY_D,
    'e': e.KEY_E, 'f': e.KEY_F, 'g': e.KEY_G, 'h': e.KEY_H,
    'i': e.KEY_I, 'j': e.KEY_J, 'k': e.KEY_K, 'l': e.KEY_L,
    'm': e.KEY_M, 'n': e.KEY_N, 'o': e.KEY_O, 'p': e.KEY_P,
    'q': e.KEY_Q, 'r': e.KEY_R, 's': e.KEY_S, 't': e.KEY_T,
    'u': e.KEY_U, 'v': e.KEY_V, 'w': e.KEY_W, 'x': e.KEY_X,
    'y': e.KEY_Y, 'z': e.KEY_Z,
    'A': e.KEY_A, 'B': e.KEY_B, 'C': e.KEY_C, 'D': e.KEY_D,
    'E': e.KEY_E, 'F': e.KEY_F, 'G': e.KEY_G, 'H': e.KEY_H,
    'I': e.KEY_I, 'J': e.KEY_J, 'K': e.KEY_K, 'L': e.KEY_L,
    'M': e.KEY_M, 'N': e.KEY_N, 'O': e.KEY_O, 'P': e.KEY_P,
    'Q': e.KEY_Q, 'R': e.KEY_R, 'S': e.KEY_S, 'T': e.KEY_T,
    'U': e.KEY_U, 'V': e.KEY_V, 'W': e.KEY_W, 'X': e.KEY_X,
    'Y': e.KEY_Y, 'Z': e.KEY_Z,
    '0': e.KEY_0, '1': e.KEY_1, '2': e.KEY_2, '3': e.KEY_3,
    '4': e.KEY_4, '5': e.KEY_5, '6': e.KEY_6, '7': e.KEY_7,
    '8': e.KEY_8, '9': e.KEY_9,
    ' ': e.KEY_SPACE,
    '-': e.KEY_MINUS, '_': e.KEY_MINUS,
    '=': e.KEY_EQUAL, '+': e.KEY_EQUAL,
    '[': e.KEY_LEFTBRACE, '{': e.KEY_LEFTBRACE,
    ']': e.KEY_RIGHTBRACE, '}': e.KEY_RIGHTBRACE,
    '\\': e.KEY_BACKSLASH, '|': e.KEY_BACKSLASH,
    ';': e.KEY_SEMICOLON, ':': e.KEY_SEMICOLON,
    "'": e.KEY_APOSTROPHE, '"': e.KEY_APOSTROPHE,
    '`': e.KEY_GRAVE, '~': e.KEY_GRAVE,
    ',': e.KEY_COMMA, '<': e.KEY_COMMA,
    '.': e.KEY_DOT, '>': e.KEY_DOT,
    '/': e.KEY_SLASH, '?': e.KEY_SLASH,
    '!': e.KEY_1, '@': e.KEY_2, '#': e.KEY_3, '$': e.KEY_4,
    '%': e.KEY_5, '^': e.KEY_6, '&': e.KEY_7, '*': e.KEY_8,
    '(': e.KEY_9, ')': e.KEY_0,
}

# 需要 Shift 的字符
SHIFT_CHARS = set('ABCDEFGHIJKLMNOPQRSTUVWXYZ!@#$%^&*()_+{}|:"<>?~')


class VirtualKeyboard:
    def __init__(self):
        key_codes = set()
        for code in range(e.KEY_A, e.KEY_Z + 1):
            key_codes.add(code)
        for code in range(e.KEY_0, e.KEY_9 + 1):
            key_codes.add(code)
        key_codes.update([
            e.KEY_SPACE, e.KEY_ENTER, e.KEY_LEFTSHIFT,
            e.KEY_MINUS, e.KEY_EQUAL, e.KEY_LEFTBRACE, e.KEY_RIGHTBRACE,
            e.KEY_BACKSLASH, e.KEY_SEMICOLON, e.KEY_APOSTROPHE,
            e.KEY_GRAVE, e.KEY_COMMA, e.KEY_DOT, e.KEY_SLASH,
        ])

        self.capabilities = {e.EV_KEY: list(key_codes)}

        try:
            self.ui = UInput(
                events=self.capabilities,
                name="Virtual Lockscreen Keyboard",
                vendor=0x1234,
                product=0x5678
            )
        except Exception as ex:
            print(f"[-] 创建设备失败: {ex}")
            raise

    def close(self):
        if hasattr(self, 'ui'):
            self.ui.close()

    def press_key(self, key_code):
        """按下并释放一个键"""
        self.ui.write(e.EV_KEY, key_code, 1)
        self.ui.syn()
        time.sleep(0.05)  # 增加按下时间
        self.ui.write(e.EV_KEY, key_code, 0)
        self.ui.syn()
        time.sleep(0.05)  # 增加释放间隔

    def type_text(self, text):
        """输入文本"""
        print(f"[*] 输入文本: '{text}' (长度: {len(text)})")
        for i, char in enumerate(text):
            if char in KEY_MAPPING:
                key_code = KEY_MAPPING[char]
                needs_shift = char in SHIFT_CHARS

                print(f"  [{i+1}/{len(text)}] 输入 '{char}'", end="")
                if needs_shift:
                    print(" (需Shift)", end="")
                    self.ui.write(e.EV_KEY, e.KEY_LEFTSHIFT, 1)
                    self.ui.syn()
                    time.sleep(0.03)

                self.press_key(key_code)

                if needs_shift:
                    self.ui.write(e.EV_KEY, e.KEY_LEFTSHIFT, 0)
                    self.ui.syn()
                    time.sleep(0.03)

                time.sleep(0.05)  # 字符间延迟
                print(" ✓")
            else:
                print(f"[!] 跳过不支持字符: '{char}'")


def main():
    parser = argparse.ArgumentParser(description='锁屏解锁工具')
    parser.add_argument('password', nargs='?', help='密码')
    parser.add_argument('-p', '--password-file', help='从文件读取密码')
    parser.add_argument('--wake-delay', type=float, default=1.0,
                        help='唤醒后等待时间(秒)')
    parser.add_argument('--start-delay', type=float, default=0.5,
                        help='启动后等待时间(秒)')
    parser.add_argument('-n', '--no-wake', action='store_true',
                        help='不需要唤醒(直接输入密码)')

    args = parser.parse_args()

    # 获取密码
    password = args.password
    if args.password_file:
        with open(args.password_file, 'r') as f:
            password = f.read().strip()

    if not password:
        print("[-] 请提供密码: python3 lockscreen_keyboard_full.py '密码'")
        sys.exit(1)

    print("[*] 创建虚拟键盘...")
    vk = VirtualKeyboard()

    try:
        print(f"[*] 等待 {args.start_delay} 秒...")
        time.sleep(args.start_delay)

        if not args.no_wake:
            # 步骤1: 唤醒
            print("[*] 步骤1: 按 Enter 唤醒...")
            vk.press_key(e.KEY_ENTER)
            print(f"[*] 等待 {args.wake_delay} 秒让界面响应...")
            time.sleep(args.wake_delay)

        # 步骤2: 输入密码
        print("[*] 步骤2: 输入密码...")
        vk.type_text(password)

        # 步骤3: 提交
        print("[*] 步骤3: 按 Enter 提交...")
        vk.press_key(e.KEY_ENTER)

        print("[+] 完成!")

    except KeyboardInterrupt:
        print("\n[!] 中断")
    finally:
        vk.close()


if __name__ == '__main__':
    main()
