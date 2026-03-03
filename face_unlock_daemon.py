#!/usr/bin/env python3
"""
人脸识别自动解锁守护进程

监听 GNOME 锁屏事件，锁屏时启动限时识别 helper，
识别成功后自动输入密码解锁。
"""

from __future__ import annotations

import logging
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

# 添加当前目录到 path，以便导入配置
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import face_unlock_config as config


log_format = "%(asctime)s [%(levelname)s] %(message)s"
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format=log_format,
    handlers=[
        logging.StreamHandler(),
    ] + ([logging.FileHandler(config.LOG_FILE)] if config.LOG_FILE else []),
)
logger = logging.getLogger(__name__)


class FaceUnlockDaemon:
    """人脸识别解锁守护进程。"""

    def __init__(self) -> None:
        self.running = False
        self.is_locked = False
        self.recognition_process: Optional[subprocess.Popen[str]] = None
        self.recognition_thread: Optional[threading.Thread] = None
        self.stop_event = threading.Event()
        self.state_lock = threading.RLock()
        self.loop = None

        self.recognition_generation = 0
        self.last_lock_signal_ts = 0.0
        self.last_unlock_signal_ts = 0.0

        self.unlock_attempts = 0
        self.successful_unlocks = 0

    def start(self) -> bool:
        """启动守护进程。"""
        logger.info("=" * 50)
        logger.info("人脸识别解锁守护进程启动")
        logger.info("目标用户: %s", config.TARGET_LABEL)
        logger.info("相机索引: %s", config.CAMERA_INDEX)
        logger.info("相机设备: %s", config.CAMERA_DEVICE)
        if config.RECOGNITION_TIMEOUT > 0:
            logger.info("识别总超时: %.1f 秒", config.RECOGNITION_TIMEOUT)
        else:
            logger.info("识别总超时: 无限")
        if config.MAX_RECOGNITION_ATTEMPTS > 0:
            logger.info("最大识别尝试次数: %s", config.MAX_RECOGNITION_ATTEMPTS)
        else:
            logger.info("最大识别尝试次数: 无限")
        logger.info("=" * 50)

        errors = config.validate_config()
        if errors:
            for error in errors:
                logger.error("配置错误: %s", error)
            logger.error("请修复配置错误后重试")
            return False

        self.running = True
        self.stop_event.clear()

        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

        try:
            self._listen_dbus()
        except Exception as exc:
            logger.error("守护进程异常: %s", exc)
            self.running = False
            return False

        return True

    def stop(self) -> None:
        """停止守护进程。"""
        logger.info("正在停止守护进程...")
        self.running = False
        self.stop_event.set()
        self._stop_recognition()

        loop = self.loop
        if loop is not None:
            try:
                loop.quit()
                logger.info("GLib main loop 已退出")
            except Exception as exc:
                logger.warning("退出 GLib main loop 失败: %s", exc)

    def _signal_handler(self, signum, _frame) -> None:
        logger.info("收到信号 %s，准备退出...", signum)
        self.stop()

    def _listen_dbus(self) -> None:
        """
        监听 GNOME 锁屏 dbus 信号，失败时退回轮询模式。
        """
        try:
            import dbus
            from dbus.mainloop.glib import DBusGMainLoop
            from gi.repository import GLib

            DBusGMainLoop(set_as_default=True)
            bus = dbus.SessionBus()
            bus.add_signal_receiver(
                self._on_lock_changed,
                dbus_interface=config.GNOME_SCREENSAVER_INTERFACE,
                signal_name="ActiveChanged",
            )

            logger.info("已连接到 GNOME ScreenSaver dbus 接口")
            logger.info("等待锁屏事件...")

            initial_locked = self._is_screen_locked()
            logger.info("当前锁屏状态: %s", "已锁定" if initial_locked else "未锁定")

            self.loop = GLib.MainLoop()
            try:
                self.loop.run()
            except KeyboardInterrupt:
                logger.info("收到中断信号")
                self.stop()
            finally:
                self.loop = None
        except ImportError:
            logger.warning("dbus 或 gi 模块未安装，使用轮询模式")
            self._polling_mode()
        except Exception as exc:
            logger.error("dbus 监听失败: %s", exc)
            logger.info("切换到轮询模式")
            self._polling_mode()

    def _on_lock_changed(self, is_active) -> None:
        """
        锁屏状态变化回调。

        Args:
            is_active: True 表示锁屏，False 表示解锁
        """
        now = time.monotonic()

        if bool(is_active):
            with self.state_lock:
                if now - self.last_lock_signal_ts < config.LOCK_EVENT_DEBOUNCE_SEC:
                    logger.debug("忽略重复锁屏信号")
                    return
                self.last_lock_signal_ts = now
                already_locked = self.is_locked

            if already_locked:
                logger.debug("收到锁屏信号，但当前已处于锁屏状态")
                return

            logger.info("检测到锁屏事件")
            self._on_screen_locked(source="dbus")
            return

        with self.state_lock:
            if now - self.last_unlock_signal_ts < config.UNLOCK_EVENT_DEBOUNCE_SEC:
                logger.debug("忽略重复解锁信号")
                return
            self.last_unlock_signal_ts = now
            already_unlocked = not self.is_locked

        if already_unlocked:
            logger.debug("收到解锁信号，但当前已处于解锁状态")
            return

        if not self._confirm_lock_state(expected_locked=False):
            logger.warning("收到解锁信号，但状态确认仍为锁定，忽略本次事件")
            return

        logger.info("检测到解锁事件")
        self._on_screen_unlocked(source="dbus")

    def _polling_mode(self) -> None:
        """
        轮询模式：定期检查锁屏状态。
        """
        logger.info("使用轮询模式检查锁屏状态")
        last_state = self._is_screen_locked()
        logger.info("当前锁屏状态: %s", "已锁定" if last_state else "未锁定")

        while self.running:
            if self._sleep_with_stop(1.0):
                break

            current_state = self._is_screen_locked()
            if current_state == last_state:
                continue

            last_state = current_state
            if current_state:
                logger.info("检测到锁屏事件 (轮询)")
                self._on_screen_locked(source="polling")
            else:
                logger.info("检测到解锁事件 (轮询)")
                self._on_screen_unlocked(source="polling")

    def _confirm_lock_state(self, *, expected_locked: bool, attempts: int = 3, delay: float = 0.2) -> bool:
        """
        对锁屏状态进行短时间二次确认，过滤瞬时抖动事件。
        """
        for attempt in range(1, attempts + 1):
            current_state = self._is_screen_locked()
            if current_state == expected_locked:
                return True
            logger.debug(
                "锁屏状态确认未通过: expected=%s current=%s attempt=%s/%s",
                expected_locked,
                current_state,
                attempt,
                attempts,
            )
            if attempt < attempts:
                time.sleep(delay)
        return False

    def _is_screen_locked(self) -> bool:
        """
        检查屏幕是否锁定。
        """
        try:
            try:
                import dbus

                bus = dbus.SessionBus()
                proxy = bus.get_object(
                    config.GNOME_SCREENSAVER_INTERFACE,
                    config.GNOME_SCREENSAVER_PATH,
                )
                iface = dbus.Interface(proxy, dbus_interface=config.GNOME_SCREENSAVER_INTERFACE)
                return bool(iface.GetActive())
            except Exception as exc:
                logger.debug("dbus 查询锁屏状态失败: %s", exc)

            session_id = os.environ.get("XDG_SESSION_ID", "").strip()
            if session_id:
                result = subprocess.run(
                    ["loginctl", "show-session", session_id, "-p", "LockedHint", "--value"],
                    capture_output=True,
                    text=True,
                    timeout=2,
                )
                locked_hint = result.stdout.strip().lower()
                if locked_hint == "yes":
                    return True
                if locked_hint == "no":
                    return False

            result = subprocess.run(
                ["gnome-screensaver-command", "-q"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            output = result.stdout.strip().lower()
            if "is active" in output:
                return True
            if "is inactive" in output:
                return False

            return False
        except Exception as exc:
            logger.debug("检查锁屏状态失败: %s", exc)
            return False

    def _on_screen_locked(self, *, source: str) -> None:
        """屏幕锁定时的处理。"""
        with self.state_lock:
            if self.is_locked:
                return
            self.is_locked = True
            self.unlock_attempts = 0
            # 上一次解锁会通过 _stop_recognition() 置位 stop_event；
            # 新一轮锁屏开始前必须清掉，否则启动延迟阶段就会被误判为“已停止”。
            self.stop_event.clear()

        logger.info("屏幕已锁定，启动人脸识别... (source=%s)", source)

        if config.UNLOCK_START_DELAY > 0 and self._sleep_with_stop(config.UNLOCK_START_DELAY):
            return

        with self.state_lock:
            if not self.running or not self.is_locked:
                logger.debug("锁屏延迟结束后状态已变化，取消启动识别线程")
                return

        self._start_recognition()

    def _on_screen_unlocked(self, *, source: str) -> None:
        """屏幕解锁时的处理。"""
        with self.state_lock:
            if not self.is_locked:
                return
            self.is_locked = False

        logger.info("屏幕已解锁，停止人脸识别... (source=%s)", source)
        self._stop_recognition()

        with self.state_lock:
            self.unlock_attempts = 0

    def _start_recognition(self) -> None:
        """启动识别线程。"""
        if self.recognition_process or (self.recognition_thread and self.recognition_thread.is_alive()):
            self._stop_recognition()

        self.stop_event.clear()
        with self.state_lock:
            self.recognition_generation += 1
            generation = self.recognition_generation

        thread = threading.Thread(
            target=self._recognition_loop,
            args=(generation,),
            name=f"face-recognition-{generation}",
            daemon=True,
        )
        self.recognition_thread = thread
        thread.start()
        logger.info("识别线程已启动 (generation=%s)", generation)

    def _stop_recognition(self) -> None:
        """停止识别线程和识别 helper 进程。"""
        self.stop_event.set()

        process = self.recognition_process
        if process is not None:
            try:
                process.terminate()
                process.wait(timeout=3)
                logger.info("识别 helper 已终止")
            except subprocess.TimeoutExpired:
                logger.warning("识别 helper 终止超时，强制 kill")
                process.kill()
                process.wait(timeout=3)
            except Exception as exc:
                logger.warning("停止识别 helper 失败: %s", exc)
            finally:
                if self.recognition_process is process:
                    self.recognition_process = None

        thread = self.recognition_thread
        current_thread = threading.current_thread()
        if thread is not None and thread.is_alive() and thread is not current_thread:
            thread.join(timeout=5)
            if thread.is_alive():
                logger.warning("识别线程在 5 秒内未退出")
            else:
                logger.info("识别线程已退出")

        if thread is current_thread or thread is None or not thread.is_alive():
            self.recognition_thread = None

    def _recognition_loop(self, generation: int) -> None:
        """
        识别循环：在锁屏状态下反复调用限时识别 helper。
        """
        logger.info("识别循环开始 (generation=%s)", generation)
        session_start = time.monotonic()

        try:
            while self.running and self.is_locked and not self.stop_event.is_set():
                if generation != self.recognition_generation:
                    logger.info("检测到新的识别 generation，旧线程退出 (generation=%s)", generation)
                    break

                elapsed = time.monotonic() - session_start
                if config.RECOGNITION_TIMEOUT > 0 and elapsed > config.RECOGNITION_TIMEOUT:
                    logger.warning("识别超时 (%.1f秒)，放弃本次解锁", config.RECOGNITION_TIMEOUT)
                    break

                if config.MAX_RECOGNITION_ATTEMPTS > 0 and self.unlock_attempts >= config.MAX_RECOGNITION_ATTEMPTS:
                    logger.warning("达到最大尝试次数 (%s)，放弃本次解锁", config.MAX_RECOGNITION_ATTEMPTS)
                    break

                attempt_no = self.unlock_attempts + 1
                if config.MAX_RECOGNITION_ATTEMPTS > 0:
                    logger.info("开始第 %s/%s 次识别尝试", attempt_no, config.MAX_RECOGNITION_ATTEMPTS)
                else:
                    logger.info("开始第 %s 次识别尝试 (无限重试模式)", attempt_no)
                result = self._run_recognition_once(attempt_no)

                if not self.running or self.stop_event.is_set() or not self.is_locked:
                    break

                if result == "recognized":
                    logger.info("识别到目标用户，开始执行解锁")
                    if self._perform_unlock():
                        if self._wait_for_unlock_confirmation():
                            self.successful_unlocks += 1
                            logger.info("解锁成功！(本次尝试: %s 次)", attempt_no)
                            break

                        self.unlock_attempts += 1
                        logger.warning("密码已输入，但在 %.1f 秒内未确认解锁", config.UNLOCK_CONFIRM_TIMEOUT)
                    else:
                        self.unlock_attempts += 1
                        logger.warning("解锁失败，等待 %.1f 秒后重试...", config.RECOGNITION_RETRY_DELAY)
                elif result == "stopped":
                    logger.info("识别 helper 已停止，结束识别循环")
                    break
                else:
                    self.unlock_attempts += 1
                    if result == "error":
                        logger.warning("识别 helper 运行失败，等待 %.1f 秒后重试...", config.RECOGNITION_RETRY_DELAY)
                    else:
                        if config.MAX_RECOGNITION_ATTEMPTS > 0:
                            logger.info("本轮未识别到目标用户，等待 %.1f 秒后重试...", config.RECOGNITION_RETRY_DELAY)
                        else:
                            logger.info("本轮未识别到目标用户，等待 %.1f 秒后继续监测...", config.RECOGNITION_RETRY_DELAY)

                if config.MAX_RECOGNITION_ATTEMPTS > 0 and self.unlock_attempts >= config.MAX_RECOGNITION_ATTEMPTS:
                    logger.warning("达到最大尝试次数 (%s)，停止重试", config.MAX_RECOGNITION_ATTEMPTS)
                    break

                if self._sleep_with_stop(config.RECOGNITION_RETRY_DELAY):
                    break
        finally:
            logger.info(
                "识别循环结束 (generation=%s, attempts=%s, successful_unlocks=%s)",
                generation,
                self.unlock_attempts,
                self.successful_unlocks,
            )
            if self.recognition_thread is threading.current_thread():
                self.recognition_thread = None

    def _run_recognition_once(self, attempt_no: int) -> str:
        """
        执行一次限时识别。

        Returns:
            "recognized" | "no_match" | "error" | "stopped"
        """
        helper_path = Path(config.RECOGNIZER_SCRIPT_PATH)
        cmd = [
            config.EMEET_VENV_PYTHON,
            str(helper_path),
            "--project-path",
            config.EMEET_PROJECT_PATH,
            "--camera",
            str(config.CAMERA_INDEX),
            "--device",
            config.CAMERA_DEVICE,
            "--target-label",
            config.TARGET_LABEL,
            "--gallery-path",
            config.FACE_GALLERY_PATH,
            "--rec-model-path",
            config.ARCFACE_MODEL_PATH,
            "--match-threshold",
            str(config.MATCH_THRESHOLD),
            "--min-face-ratio",
            str(config.MIN_FACE_RATIO),
            "--timeout-sec",
            str(config.RECOGNITION_ATTEMPT_TIMEOUT),
            "--width",
            str(config.CAMERA_WIDTH),
            "--height",
            str(config.CAMERA_HEIGHT),
            "--log-level",
            "DEBUG" if config.DEBUG_MODE else "INFO",
        ]

        logger.info("启动识别 helper (attempt=%s): %s", attempt_no, " ".join(cmd[:-2]))

        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"

        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                cwd=config.EMEET_PROJECT_PATH,
                env=env,
            )
            self.recognition_process = process

            stdout, stderr = process.communicate(timeout=config.RECOGNITION_ATTEMPT_TIMEOUT + 5.0)
            self._log_subprocess_output("recognizer", stdout, stderr)
            logger.info("识别 helper 退出码: %s", process.returncode)

            if process.returncode == 0:
                return "recognized"
            if process.returncode == 1:
                return "no_match"
            if process.returncode == 130:
                return "stopped"
            if process.returncode in (-signal.SIGTERM, -signal.SIGINT) and self.stop_event.is_set():
                return "stopped"
            return "error"
        except subprocess.TimeoutExpired:
            logger.error("识别 helper 执行超时")
            process = self.recognition_process
            if process is not None:
                process.kill()
                stdout, stderr = process.communicate()
                self._log_subprocess_output("recognizer", stdout, stderr)
            return "error"
        except Exception as exc:
            logger.error("识别过程出错: %s", exc)
            return "error"
        finally:
            self.recognition_process = None

    def _wait_for_unlock_confirmation(self) -> bool:
        """
        等待系统确认已解锁。若 dbus 信号丢失，则用状态查询兜底。
        """
        deadline = time.monotonic() + config.UNLOCK_CONFIRM_TIMEOUT
        while time.monotonic() < deadline and self.running and not self.stop_event.is_set():
            if not self.is_locked:
                return True

            if not self._is_screen_locked():
                logger.info("通过状态查询确认屏幕已解锁")
                self._on_screen_unlocked(source="state-check")
                return True

            time.sleep(0.2)

        return not self.is_locked

    def _perform_unlock(self) -> bool:
        """
        调用 lockscreen_keyboard_full.py 输入密码。
        """
        password_file_path = None
        try:
            password = config.get_password()
            if not password:
                logger.error("密码为空，无法解锁")
                return False

            unlock_script = Path(__file__).resolve().with_name("lockscreen_keyboard_full.py")
            if not unlock_script.exists():
                logger.error("解锁脚本不存在: %s", unlock_script)
                return False

            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                prefix="face-unlock-password-",
                delete=False,
            ) as handle:
                handle.write(password)
                handle.flush()
                password_file_path = handle.name
            os.chmod(password_file_path, 0o600)

            cmd = [
                "sudo",
                "-n",
                "python3",
                str(unlock_script),
                "--password-file",
                password_file_path,
                "--wake-delay",
                str(config.UNLOCK_WAKE_DELAY),
                "--start-delay",
                str(config.UNLOCK_SCRIPT_START_DELAY),
                "--char-delay",
                str(config.TYPING_DELAY),
                "--enter-delay",
                str(config.ENTER_DELAY),
                "--key-hold-delay",
                str(config.KEY_HOLD_DELAY),
                "--key-release-delay",
                str(config.KEY_RELEASE_DELAY),
            ]
            if not config.UNLOCK_USE_WAKE:
                cmd.append("--no-wake")

            logger.info("执行解锁脚本: sudo -n python3 %s ...", unlock_script.name)
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
            )

            if result.stdout:
                logger.info("解锁脚本已输出调试信息，内容已省略以避免记录敏感按键数据")
            if result.stderr:
                for line in result.stderr.strip().splitlines():
                    if line:
                        logger.info("[unlock:stderr] %s", line)

            if result.returncode == 0:
                logger.info("密码输入完成，等待系统确认解锁")
                return True

            logger.error("解锁脚本执行失败，退出码: %s", result.returncode)
            return False
        except subprocess.TimeoutExpired:
            logger.error("解锁脚本执行超时")
            return False
        except Exception as exc:
            logger.error("解锁过程出错: %s", exc)
            return False
        finally:
            if password_file_path:
                try:
                    os.unlink(password_file_path)
                except FileNotFoundError:
                    pass
                except Exception as exc:
                    logger.warning("删除临时密码文件失败: %s", exc)

    def _log_subprocess_output(self, prefix: str, stdout: str, stderr: str) -> None:
        """
        将子进程输出逐行转写到当前日志中。
        """
        if stdout:
            for line in stdout.strip().splitlines():
                if line:
                    logger.info("[%s:stdout] %s", prefix, line)

        if stderr:
            for line in stderr.strip().splitlines():
                if line:
                    logger.info("[%s:stderr] %s", prefix, line)

    def _sleep_with_stop(self, seconds: float) -> bool:
        """
        可中断 sleep。

        Returns:
            True 表示被 stop 事件打断。
        """
        deadline = time.monotonic() + max(0.0, seconds)
        while time.monotonic() < deadline:
            if self.stop_event.is_set() or not self.running:
                return True
            time.sleep(min(0.1, deadline - time.monotonic()))
        return self.stop_event.is_set() or not self.running

    def _unlock_check_loop(self) -> None:
        """
        兼容保留，逻辑已由 dbus + 状态确认覆盖。
        """
        pass


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(
        description="人脸识别自动解锁守护进程",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python3 face_unlock_daemon.py --test
  python3 face_unlock_daemon.py --verbose
        """,
    )

    parser.add_argument("--test", action="store_true", help="测试模式：执行识别循环，不监听锁屏事件")
    parser.add_argument("--daemon", "-d", action="store_true", help="兼容参数，无额外行为")
    parser.add_argument("--verbose", "-v", action="store_true", help="详细输出")

    args = parser.parse_args()

    if args.verbose:
        config.DEBUG_MODE = True
        config.LOG_LEVEL = "DEBUG"
        logging.getLogger().setLevel(logging.DEBUG)

    daemon = FaceUnlockDaemon()

    if args.test:
        logger.info("测试模式：执行一次锁屏识别流程...")
        daemon.running = True
        daemon.is_locked = True
        daemon.stop_event.clear()
        daemon.recognition_generation = 1
        daemon._recognition_loop(generation=1)
        return

    daemon.start()


if __name__ == "__main__":
    main()
