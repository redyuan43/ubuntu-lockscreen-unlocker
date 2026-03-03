#!/usr/bin/env python3
"""
人脸识别自动解锁配置文件
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# =============================================================================
# EMEET 项目配置
# =============================================================================

# EMEET 人脸识别项目路径
EMEET_PROJECT_PATH = "/home/dgx/github/emeet-pixy-face-tracker"

# Python 虚拟环境路径
EMEET_VENV_PYTHON = os.path.join(EMEET_PROJECT_PATH, ".venv/bin/python")

# 单次识别 helper 路径
RECOGNIZER_SCRIPT_PATH = str(BASE_DIR / "face_unlock_recognizer.py")

# 人脸 gallery 路径
FACE_GALLERY_PATH = os.path.join(EMEET_PROJECT_PATH, "var/face_gallery.json")

# ArcFace 模型路径
ARCFACE_MODEL_PATH = os.path.join(EMEET_PROJECT_PATH, "models/arcfaceresnet100-8.onnx")

# 要识别的用户标签（需要在 gallery 中注册过）
TARGET_LABEL = "dgx"

# =============================================================================
# 解锁配置
# =============================================================================

# 密码存储方式: "plaintext", "env", "keyring", "prompt"
# - plaintext: 明文存储在配置中（不推荐）
# - env: 从环境变量读取 (FACE_UNLOCK_PASSWORD)
# - keyring: 使用系统 keyring 存储
# - prompt: 每次启动时提示输入
PASSWORD_STORAGE = "keyring"

# 明文密码（仅在 PASSWORD_STORAGE="plaintext" 时使用）
# 警告：不安全！建议使用 env 或 keyring
PLAINTEXT_PASSWORD = ""

# 输入密码前的延迟（秒），等待锁屏界面完全显示
UNLOCK_START_DELAY = 1.0

# 解锁脚本启动前的延迟（秒）
UNLOCK_SCRIPT_START_DELAY = 1.0

# 唤醒锁屏后的等待时间（秒）
UNLOCK_WAKE_DELAY = 1.0

# 是否先发送 Enter 唤醒/聚焦密码输入框
UNLOCK_USE_WAKE = True

# 每个字符输入之间的延迟（秒）
TYPING_DELAY = 0.20

# 输入密码后按回车前的延迟（秒）
ENTER_DELAY = 0.50

# 单个按键按下保持时间（秒）
KEY_HOLD_DELAY = 0.10

# 单个按键释放后的等待时间（秒）
KEY_RELEASE_DELAY = 0.10

# =============================================================================
# 识别配置
# =============================================================================

# 相机设备索引
CAMERA_INDEX = 0

# 相机设备路径（用于 PTZ 控制）
CAMERA_DEVICE = "/dev/video0"

# 相机采集分辨率
CAMERA_WIDTH = 1280
CAMERA_HEIGHT = 720

# 人脸识别匹配阈值（越小越严格，默认 0.45）
MATCH_THRESHOLD = 0.45

# 最小人脸比例（相对于画面面积）
MIN_FACE_RATIO = 0.05

# =============================================================================
# 超时与重试配置
# =============================================================================

# 识别超时时间（秒），0 表示一直监测直到解锁或服务停止
RECOGNITION_TIMEOUT = 0.0

# 单次识别尝试超时时间（秒）
RECOGNITION_ATTEMPT_TIMEOUT = 5.0

# 最大识别尝试次数，0 表示无限重试
MAX_RECOGNITION_ATTEMPTS = 0

# 识别失败后等待时间（秒），再重新尝试
RECOGNITION_RETRY_DELAY = 2.0

# 解锁成功确认超时（秒），等待系统确认解锁
UNLOCK_CONFIRM_TIMEOUT = 5.0

# dbus 锁屏/解锁事件去抖时间（秒）
LOCK_EVENT_DEBOUNCE_SEC = 0.5
UNLOCK_EVENT_DEBOUNCE_SEC = 0.5

# =============================================================================
# 日志配置
# =============================================================================

# 日志级别: "DEBUG", "INFO", "WARNING", "ERROR"
LOG_LEVEL = "INFO"

# 日志文件路径（None 表示不写文件）
LOG_FILE = str(BASE_DIR / "face_unlock.log")

# =============================================================================
# 高级配置
# =============================================================================

# 是否启用蜂鸣声反馈（需要系统支持）
ENABLE_BEEP = False

# 是否启用调试模式（打印更多日志）
DEBUG_MODE = False

# dbus 锁屏信号监听配置（GNOME/GDM）
DBUS_SESSION_BUS_ADDRESS = os.environ.get("DBUS_SESSION_BUS_ADDRESS", "")

# GNOME Screensaver dbus 接口
GNOME_SCREENSAVER_INTERFACE = "org.gnome.ScreenSaver"
GNOME_SCREENSAVER_PATH = "/org/gnome/ScreenSaver"


def get_password():
    """
    获取密码，根据 PASSWORD_STORAGE 配置
    """
    if PASSWORD_STORAGE == "plaintext":
        return PLAINTEXT_PASSWORD
    elif PASSWORD_STORAGE == "env":
        return os.environ.get("FACE_UNLOCK_PASSWORD", "")
    elif PASSWORD_STORAGE == "keyring":
        try:
            import keyring
            return keyring.get_password("face-unlock", "password") or ""
        except ImportError:
            print("[!] keyring 模块未安装，请使用: pip install keyring")
            return ""
    elif PASSWORD_STORAGE == "prompt":
        import getpass
        return getpass.getpass("请输入解锁密码: ")
    else:
        return ""


def validate_config():
    """
    验证配置是否有效
    """
    errors = []
    
    # 检查 EMEET 项目路径
    if not os.path.exists(EMEET_PROJECT_PATH):
        errors.append(f"EMEET 项目路径不存在: {EMEET_PROJECT_PATH}")
    
    # 检查虚拟环境
    if not os.path.exists(EMEET_VENV_PYTHON):
        errors.append(f"EMEET 虚拟环境不存在: {EMEET_VENV_PYTHON}")

    # 检查识别 helper
    if not os.path.exists(RECOGNIZER_SCRIPT_PATH):
        errors.append(f"识别 helper 不存在: {RECOGNIZER_SCRIPT_PATH}")
    
    # 检查 gallery
    if not os.path.exists(FACE_GALLERY_PATH):
        errors.append(f"人脸 gallery 不存在: {FACE_GALLERY_PATH}，请先注册人脸")
    
    # 检查模型
    if not os.path.exists(ARCFACE_MODEL_PATH):
        errors.append(f"ArcFace 模型不存在: {ARCFACE_MODEL_PATH}")

    # 检查相机配置
    if CAMERA_INDEX < 0:
        errors.append(f"相机索引必须 >= 0: {CAMERA_INDEX}")
    if CAMERA_WIDTH <= 0 or CAMERA_HEIGHT <= 0:
        errors.append(f"相机分辨率无效: {CAMERA_WIDTH}x{CAMERA_HEIGHT}")
    if CAMERA_DEVICE and not os.path.exists(CAMERA_DEVICE):
        errors.append(f"相机设备不存在: {CAMERA_DEVICE}")

    # 检查超时/去抖配置
    if RECOGNITION_TIMEOUT < 0:
        errors.append(f"识别总超时时间必须 >= 0: {RECOGNITION_TIMEOUT}")
    if RECOGNITION_ATTEMPT_TIMEOUT <= 0:
        errors.append(f"单次识别超时时间必须 > 0: {RECOGNITION_ATTEMPT_TIMEOUT}")
    if MAX_RECOGNITION_ATTEMPTS < 0:
        errors.append(f"最大尝试次数必须 >= 0: {MAX_RECOGNITION_ATTEMPTS}")
    if RECOGNITION_RETRY_DELAY < 0:
        errors.append(f"识别重试等待时间必须 >= 0: {RECOGNITION_RETRY_DELAY}")
    if UNLOCK_CONFIRM_TIMEOUT <= 0:
        errors.append(f"解锁确认超时时间必须 > 0: {UNLOCK_CONFIRM_TIMEOUT}")
    if UNLOCK_SCRIPT_START_DELAY < 0:
        errors.append(f"解锁脚本启动延迟必须 >= 0: {UNLOCK_SCRIPT_START_DELAY}")
    if UNLOCK_WAKE_DELAY < 0:
        errors.append(f"解锁唤醒延迟必须 >= 0: {UNLOCK_WAKE_DELAY}")
    if TYPING_DELAY < 0:
        errors.append(f"字符输入间隔必须 >= 0: {TYPING_DELAY}")
    if ENTER_DELAY < 0:
        errors.append(f"提交前等待时间必须 >= 0: {ENTER_DELAY}")
    if KEY_HOLD_DELAY < 0 or KEY_RELEASE_DELAY < 0:
        errors.append("按键按下/释放延迟必须 >= 0")
    if LOCK_EVENT_DEBOUNCE_SEC < 0 or UNLOCK_EVENT_DEBOUNCE_SEC < 0:
        errors.append("锁屏/解锁事件去抖时间必须 >= 0")
    
    # 检查密码
    password = get_password()
    if not password:
        errors.append("密码未配置，请设置 FACE_UNLOCK_PASSWORD 环境变量或修改配置文件")
    
    return errors


if __name__ == "__main__":
    # 打印当前配置
    print("=== 人脸识别解锁配置 ===")
    print(f"EMEET 项目路径: {EMEET_PROJECT_PATH}")
    print(f"目标用户: {TARGET_LABEL}")
    print(f"相机索引: {CAMERA_INDEX}")
    print(f"识别超时: {'无限' if RECOGNITION_TIMEOUT == 0 else str(RECOGNITION_TIMEOUT) + '秒'}")
    print(f"单次识别超时: {RECOGNITION_ATTEMPT_TIMEOUT}秒")
    print(f"最大尝试次数: {'无限' if MAX_RECOGNITION_ATTEMPTS == 0 else MAX_RECOGNITION_ATTEMPTS}")
    print(f"密码存储方式: {PASSWORD_STORAGE}")
    
    # 验证配置
    errors = validate_config()
    if errors:
        print("\n[!] 配置错误:")
        for e in errors:
            print(f"  - {e}")
    else:
        print("\n[+] 配置验证通过")
