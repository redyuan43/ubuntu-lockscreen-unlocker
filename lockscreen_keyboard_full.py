#!/usr/bin/env python3
"""
Ubuntu lockscreen unlock helper.

This version follows the same proven input pattern as unlock_slow.sh:
1. Create a dedicated virtual device for wake/focus
2. Create a dedicated virtual device for typing
3. Create a dedicated virtual device for submit
"""

from __future__ import annotations

import argparse
import sys
import time

from evdev import UInput, ecodes as e


KEY_MAPPING = {
    "a": e.KEY_A, "b": e.KEY_B, "c": e.KEY_C, "d": e.KEY_D,
    "e": e.KEY_E, "f": e.KEY_F, "g": e.KEY_G, "h": e.KEY_H,
    "i": e.KEY_I, "j": e.KEY_J, "k": e.KEY_K, "l": e.KEY_L,
    "m": e.KEY_M, "n": e.KEY_N, "o": e.KEY_O, "p": e.KEY_P,
    "q": e.KEY_Q, "r": e.KEY_R, "s": e.KEY_S, "t": e.KEY_T,
    "u": e.KEY_U, "v": e.KEY_V, "w": e.KEY_W, "x": e.KEY_X,
    "y": e.KEY_Y, "z": e.KEY_Z,
    "A": e.KEY_A, "B": e.KEY_B, "C": e.KEY_C, "D": e.KEY_D,
    "E": e.KEY_E, "F": e.KEY_F, "G": e.KEY_G, "H": e.KEY_H,
    "I": e.KEY_I, "J": e.KEY_J, "K": e.KEY_K, "L": e.KEY_L,
    "M": e.KEY_M, "N": e.KEY_N, "O": e.KEY_O, "P": e.KEY_P,
    "Q": e.KEY_Q, "R": e.KEY_R, "S": e.KEY_S, "T": e.KEY_T,
    "U": e.KEY_U, "V": e.KEY_V, "W": e.KEY_W, "X": e.KEY_X,
    "Y": e.KEY_Y, "Z": e.KEY_Z,
    "0": e.KEY_0, "1": e.KEY_1, "2": e.KEY_2, "3": e.KEY_3,
    "4": e.KEY_4, "5": e.KEY_5, "6": e.KEY_6, "7": e.KEY_7,
    "8": e.KEY_8, "9": e.KEY_9,
    " ": e.KEY_SPACE,
    "-": e.KEY_MINUS, "_": e.KEY_MINUS,
    "=": e.KEY_EQUAL, "+": e.KEY_EQUAL,
    "[": e.KEY_LEFTBRACE, "{": e.KEY_LEFTBRACE,
    "]": e.KEY_RIGHTBRACE, "}": e.KEY_RIGHTBRACE,
    "\\": e.KEY_BACKSLASH, "|": e.KEY_BACKSLASH,
    ";": e.KEY_SEMICOLON, ":": e.KEY_SEMICOLON,
    "'": e.KEY_APOSTROPHE, '"': e.KEY_APOSTROPHE,
    "`": e.KEY_GRAVE, "~": e.KEY_GRAVE,
    ",": e.KEY_COMMA, "<": e.KEY_COMMA,
    ".": e.KEY_DOT, ">": e.KEY_DOT,
    "/": e.KEY_SLASH, "?": e.KEY_SLASH,
    "!": e.KEY_1, "@": e.KEY_2, "#": e.KEY_3, "$": e.KEY_4,
    "%": e.KEY_5, "^": e.KEY_6, "&": e.KEY_7, "*": e.KEY_8,
    "(": e.KEY_9, ")": e.KEY_0,
}

SHIFT_CHARS = set('ABCDEFGHIJKLMNOPQRSTUVWXYZ!@#$%^&*()_+{}|:"<>?~')


class StageKeyboard:
    def __init__(self, key_codes, *, name: str) -> None:
        self.ui = UInput(
            events={e.EV_KEY: sorted(set(key_codes))},
            name=name,
            vendor=0x1234,
            product=0x5678,
        )

    def close(self) -> None:
        self.ui.close()

    def __enter__(self) -> "StageKeyboard":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


def validate_password_chars(password: str) -> None:
    unsupported = [char for char in password if char not in KEY_MAPPING]
    if unsupported:
        rendered = ", ".join(repr(char) for char in unsupported)
        raise ValueError(f"unsupported password characters: {rendered}")


def tap_key(ui: UInput, key_code: int, *, hold_delay: float, release_delay: float) -> None:
    ui.write(e.EV_KEY, key_code, 1)
    ui.syn()
    time.sleep(hold_delay)
    ui.write(e.EV_KEY, key_code, 0)
    ui.syn()
    time.sleep(release_delay)


def type_password(
    ui: UInput,
    password: str,
    *,
    hold_delay: float,
    release_delay: float,
    char_delay: float,
    shift_delay: float,
) -> None:
    print(f"[*] 输入密码，长度: {len(password)}")
    for index, char in enumerate(password, start=1):
        key_code = KEY_MAPPING[char]
        needs_shift = char in SHIFT_CHARS
        print(f"  [{index}/{len(password)}] 输入第 {index} 个字符", end="")
        if needs_shift:
            print(" (需Shift)", end="")
            ui.write(e.EV_KEY, e.KEY_LEFTSHIFT, 1)
            ui.syn()
            time.sleep(shift_delay)

        tap_key(ui, key_code, hold_delay=hold_delay, release_delay=release_delay)

        if needs_shift:
            ui.write(e.EV_KEY, e.KEY_LEFTSHIFT, 0)
            ui.syn()
            time.sleep(shift_delay)

        time.sleep(char_delay)
        print(" ✓")


def build_typing_keys(password: str) -> list[int]:
    key_codes = {KEY_MAPPING[char] for char in password}
    if any(char in SHIFT_CHARS for char in password):
        key_codes.add(e.KEY_LEFTSHIFT)
    return sorted(key_codes)


def read_password(args) -> str:
    password = args.password
    if args.password_file:
        with open(args.password_file, "r", encoding="utf-8") as handle:
            password = handle.read().strip()

    if not password:
        raise ValueError("password is empty")

    validate_password_chars(password)
    return password


def main() -> int:
    parser = argparse.ArgumentParser(description="锁屏解锁工具")
    parser.add_argument("password", nargs="?", help="密码")
    parser.add_argument("-p", "--password-file", help="从文件读取密码")
    parser.add_argument("--wake-delay", type=float, default=1.0, help="唤醒后等待时间(秒)")
    parser.add_argument("--start-delay", type=float, default=0.5, help="启动后等待时间(秒)")
    parser.add_argument("--char-delay", type=float, default=0.20, help="字符之间的等待时间(秒)")
    parser.add_argument("--enter-delay", type=float, default=0.50, help="输入密码后、按提交前的等待时间(秒)")
    parser.add_argument("--key-hold-delay", type=float, default=0.10, help="单个按键按下保持时间(秒)")
    parser.add_argument("--key-release-delay", type=float, default=0.10, help="单个按键释放后的等待时间(秒)")
    parser.add_argument("--shift-delay", type=float, default=0.03, help="Shift 切换延迟(秒)")
    parser.add_argument("--stage-delay", type=float, default=0.50, help="每个阶段创建虚拟设备后的稳定等待(秒)")
    parser.add_argument("-n", "--no-wake", action="store_true", help="不需要唤醒(直接输入密码)")

    args = parser.parse_args()

    try:
        password = read_password(args)
    except ValueError as exc:
        print(f"[-] {exc}")
        return 1

    if min(
        args.wake_delay,
        args.start_delay,
        args.char_delay,
        args.enter_delay,
        args.key_hold_delay,
        args.key_release_delay,
        args.shift_delay,
        args.stage_delay,
    ) < 0:
        print("[-] 所有延迟参数都必须 >= 0")
        return 1

    try:
        print(f"[*] 等待 {args.start_delay} 秒...")
        time.sleep(args.start_delay)

        if not args.no_wake:
            print("[*] 步骤1: 按 Enter 唤醒...")
            with StageKeyboard([e.KEY_ENTER], name="WakeKB") as keyboard:
                time.sleep(args.stage_delay)
                tap_key(
                    keyboard.ui,
                    e.KEY_ENTER,
                    hold_delay=args.key_hold_delay,
                    release_delay=args.key_release_delay,
                )
            print(f"[*] 等待 {args.wake_delay} 秒让界面响应...")
            time.sleep(args.wake_delay)

        print("[*] 步骤2: 输入密码...")
        with StageKeyboard(build_typing_keys(password), name="TypeKB") as keyboard:
            time.sleep(args.stage_delay)
            type_password(
                keyboard.ui,
                password,
                hold_delay=args.key_hold_delay,
                release_delay=args.key_release_delay,
                char_delay=args.char_delay,
                shift_delay=args.shift_delay,
            )

        if args.enter_delay > 0:
            print(f"[*] 提交前等待 {args.enter_delay} 秒...")
            time.sleep(args.enter_delay)

        print("[*] 步骤3: 按 Enter 提交...")
        with StageKeyboard([e.KEY_ENTER], name="SubmitKB") as keyboard:
            time.sleep(args.stage_delay)
            tap_key(
                keyboard.ui,
                e.KEY_ENTER,
                hold_delay=args.key_hold_delay,
                release_delay=args.key_release_delay,
            )

        print("[+] 完成!")
        return 0
    except KeyboardInterrupt:
        print("\n[!] 中断")
        return 130
    except Exception as exc:
        print(f"[-] 执行失败: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
