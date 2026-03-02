#!/usr/bin/env python3
"""
Ubuntu 锁屏界面虚拟键盘输入程序
使用 uinput 内核模块创建虚拟输入设备，可在锁屏界面模拟键盘输入
"""

import sys
import time
import argparse
from evdev import UInput, ecodes as e

# 按键名称到 evdev 键码的映射
KEY_MAPPING = {
    # 字母键
    'a': e.KEY_A, 'b': e.KEY_B, 'c': e.KEY_C, 'd': e.KEY_D,
    'e': e.KEY_E, 'f': e.KEY_F, 'g': e.KEY_G, 'h': e.KEY_H,
    'i': e.KEY_I, 'j': e.KEY_J, 'k': e.KEY_K, 'l': e.KEY_L,
    'm': e.KEY_M, 'n': e.KEY_N, 'o': e.KEY_O, 'p': e.KEY_P,
    'q': e.KEY_Q, 'r': e.KEY_R, 's': e.KEY_S, 't': e.KEY_T,
    'u': e.KEY_U, 'v': e.KEY_V, 'w': e.KEY_W, 'x': e.KEY_X,
    'y': e.KEY_Y, 'z': e.KEY_Z,
    # 大写字母
    'A': e.KEY_A, 'B': e.KEY_B, 'C': e.KEY_C, 'D': e.KEY_D,
    'E': e.KEY_E, 'F': e.KEY_F, 'G': e.KEY_G, 'H': e.KEY_H,
    'I': e.KEY_I, 'J': e.KEY_J, 'K': e.KEY_K, 'L': e.KEY_L,
    'M': e.KEY_M, 'N': e.KEY_N, 'O': e.KEY_O, 'P': e.KEY_P,
    'Q': e.KEY_Q, 'R': e.KEY_R, 'S': e.KEY_S, 'T': e.KEY_T,
    'U': e.KEY_U, 'V': e.KEY_V, 'W': e.KEY_W, 'X': e.KEY_X,
    'Y': e.KEY_Y, 'Z': e.KEY_Z,
    # 数字键
    '0': e.KEY_0, '1': e.KEY_1, '2': e.KEY_2, '3': e.KEY_3,
    '4': e.KEY_4, '5': e.KEY_5, '6': e.KEY_6, '7': e.KEY_7,
    '8': e.KEY_8, '9': e.KEY_9,
    # 功能键
    'esc': e.KEY_ESC, 'escape': e.KEY_ESC,
    'tab': e.KEY_TAB,
    'space': e.KEY_SPACE, ' ': e.KEY_SPACE,
    'enter': e.KEY_ENTER, 'return': e.KEY_ENTER,
    'backspace': e.KEY_BACKSPACE,
    'delete': e.KEY_DELETE, 'del': e.KEY_DELETE,
    'insert': e.KEY_INSERT, 'ins': e.KEY_INSERT,
    'home': e.KEY_HOME,
    'end': e.KEY_END,
    'pageup': e.KEY_PAGEUP, 'pgup': e.KEY_PAGEUP,
    'pagedown': e.KEY_PAGEDOWN, 'pgdn': e.KEY_PAGEDOWN,
    # 方向键
    'up': e.KEY_UP,
    'down': e.KEY_DOWN,
    'left': e.KEY_LEFT,
    'right': e.KEY_RIGHT,
    # 特殊字符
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
}

# 需要 Shift 组合的字符
SHIFT_CHARS = set('ABCDEFGHIJKLMNOPQRSTUVWXYZ!@#$%^&*()_+{}|:"<>?~')


class VirtualKeyboard:
    """虚拟键盘类，用于模拟键盘输入"""

    def __init__(self):
        """初始化虚拟输入设备"""
        # 定义设备支持的事件类型 - 使用范围而不是单独列出每个键
        # 获取所有需要的键码
        key_codes = set()

        # 字母键 A-Z
        for code in range(e.KEY_A, e.KEY_Z + 1):
            key_codes.add(code)

        # 数字键 0-9
        for code in range(e.KEY_0, e.KEY_9 + 1):
            key_codes.add(code)

        # 功能键
        key_codes.update([
            e.KEY_ESC, e.KEY_TAB, e.KEY_SPACE, e.KEY_ENTER,
            e.KEY_BACKSPACE, e.KEY_DELETE, e.KEY_INSERT,
            e.KEY_HOME, e.KEY_END, e.KEY_PAGEUP, e.KEY_PAGEDOWN,
            e.KEY_UP, e.KEY_DOWN, e.KEY_LEFT, e.KEY_RIGHT,
            e.KEY_MINUS, e.KEY_EQUAL, e.KEY_LEFTBRACE, e.KEY_RIGHTBRACE,
            e.KEY_BACKSLASH, e.KEY_SEMICOLON, e.KEY_APOSTROPHE,
            e.KEY_GRAVE, e.KEY_COMMA, e.KEY_DOT, e.KEY_SLASH,
            e.KEY_LEFTSHIFT, e.KEY_RIGHTSHIFT,
            e.KEY_LEFTCTRL, e.KEY_RIGHTCTRL,
            e.KEY_LEFTALT, e.KEY_RIGHTALT,
        ])

        self.capabilities = {
            e.EV_KEY: list(key_codes),
        }

        # 创建设备
        try:
            self.ui = UInput(
                events=self.capabilities,
                name="Virtual Lockscreen Keyboard",
                vendor=0x1234,
                product=0x5678,
                version=0x1
            )
            print(f"[+] 虚拟键盘设备已创建: {self.ui.name}")
            print(f"[+] 设备路径: {self.ui.device}")
        except Exception as ex:
            print(f"[-] 创建设备失败: {ex}")
            print("[-] 请确保以 root 权限运行，或已配置 udev 规则")
            raise

    def close(self):
        """关闭虚拟设备"""
        if hasattr(self, 'ui'):
            self.ui.close()
            print("[+] 虚拟键盘设备已关闭")

    def _send_key_event(self, key_code, value):
        """发送按键事件"""
        self.ui.write(e.EV_KEY, key_code, value)
        self.ui.syn()

    def press_key(self, key_code):
        """按下并释放一个键"""
        self._send_key_event(key_code, 1)  # 按下
        time.sleep(0.01)
        self._send_key_event(key_code, 0)  # 释放
        time.sleep(0.01)

    def hold_key(self, key_code):
        """按住一个键（不释放）"""
        self._send_key_event(key_code, 1)

    def release_key(self, key_code):
        """释放一个键"""
        self._send_key_event(key_code, 0)

    def type_text(self, text, delay=0.01):
        """
        输入一串文本

        Args:
            text: 要输入的文本
            delay: 每个字符之间的延迟（秒）
        """
        print(f"[*] 正在输入: {text}")
        for char in text:
            if char in KEY_MAPPING:
                key_code = KEY_MAPPING[char]

                # 检查是否需要 Shift
                needs_shift = char in SHIFT_CHARS

                if needs_shift:
                    self.hold_key(e.KEY_LEFTSHIFT)
                    time.sleep(0.01)

                self.press_key(key_code)

                if needs_shift:
                    self.release_key(e.KEY_LEFTSHIFT)
                    time.sleep(0.01)

                time.sleep(delay)
            else:
                print(f"[!] 警告: 不支持字符 '{char}'，已跳过")

    def press_special(self, key_name):
        """
        按下特殊键

        Args:
            key_name: 特殊键名称（如 'enter', 'tab', 'esc' 等）
        """
        key_name = key_name.lower()
        if key_name in KEY_MAPPING:
            self.press_key(KEY_MAPPING[key_name])
        else:
            print(f"[!] 警告: 不支持的按键 '{key_name}'")

    def hotkey(self, *keys):
        """
        发送组合键

        Args:
            *keys: 按键名称列表（如 'ctrl', 'alt', 'delete'）
        """
        key_codes = []
        for key in keys:
            key = key.lower()
            if key in ('ctrl', 'leftctrl', 'lctrl'):
                key_codes.append(e.KEY_LEFTCTRL)
            elif key in ('rctrl', 'rightctrl'):
                key_codes.append(e.KEY_RIGHTCTRL)
            elif key in ('alt', 'leftalt', 'lalt'):
                key_codes.append(e.KEY_LEFTALT)
            elif key in ('ralt', 'rightalt'):
                key_codes.append(e.KEY_RIGHTALT)
            elif key in ('shift', 'leftshift', 'lshift'):
                key_codes.append(e.KEY_LEFTSHIFT)
            elif key in ('rshift', 'rightshift'):
                key_codes.append(e.KEY_RIGHTSHIFT)
            elif key in KEY_MAPPING:
                key_codes.append(KEY_MAPPING[key])
            else:
                print(f"[!] 警告: 不支持的按键 '{key}'")

        # 依次按下所有键
        for code in key_codes:
            self.hold_key(code)
            time.sleep(0.01)

        # 依次释放所有键
        for code in reversed(key_codes):
            self.release_key(code)
            time.sleep(0.01)


def main():
    parser = argparse.ArgumentParser(
        description='Ubuntu 锁屏界面虚拟键盘输入程序',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  sudo python3 lockscreen_keyboard.py "password"        # 直接输入密码（位置参数）
  sudo python3 lockscreen_keyboard.py -t "password"     # 使用选项输入密码
  sudo python3 lockscreen_keyboard.py -k enter          # 按回车键
  sudo python3 lockscreen_keyboard.py --hotkey ctrl alt t  # 发送组合键
  sudo python3 lockscreen_keyboard.py -t "user" -k tab -t "pass" -k enter
        '''
    )

    parser.add_argument('text_pos', type=str, nargs='?',
                        help='要输入的文本（位置参数，与 -t 选项二选一）')
    parser.add_argument('-t', '--text', action='append',
                        help='要输入的文本（可多次使用）')
    parser.add_argument('-k', '--key', action='append',
                        help='按下的特殊键（如 enter, tab, esc 等，可多次使用）')
    parser.add_argument('--hotkey', nargs='+',
                        help='组合键（如 ctrl alt delete）')
    parser.add_argument('-d', '--delay', type=float, default=0.01,
                        help='字符间延迟（秒，默认 0.01）')
    parser.add_argument('--wait', type=float, default=0.5,
                        help='启动后等待时间（秒，默认 0.5）')

    args = parser.parse_args()

    # 合并位置参数和选项参数
    all_texts = []
    if args.text_pos:
        all_texts.append(args.text_pos)
    if args.text:
        all_texts.extend(args.text)

    if not any([all_texts, args.key, args.hotkey]):
        parser.print_help()
        sys.exit(1)

    # 创建虚拟键盘
    try:
        vk = VirtualKeyboard()
    except Exception:
        sys.exit(1)

    try:
        # 等待设备初始化
        print(f"[*] 等待 {args.wait} 秒后开始输入...")
        time.sleep(args.wait)

        # 执行输入操作
        if all_texts:
            for text in all_texts:
                vk.type_text(text, delay=args.delay)

        if args.key:
            for key in args.key:
                vk.press_special(key)

        if args.hotkey:
            vk.hotkey(*args.hotkey)

        print("[+] 输入完成")

    except KeyboardInterrupt:
        print("\n[!] 用户中断")
    finally:
        vk.close()


if __name__ == '__main__':
    main()
