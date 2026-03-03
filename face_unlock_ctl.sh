#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICE_NAME="face-unlock"
SYSTEMD_DIR="$HOME/.config/systemd/user"
SERVICE_FILE="$SYSTEMD_DIR/$SERVICE_NAME.service"
APPLICATIONS_DIR="$HOME/.local/share/applications"
KEYRING_SERVICE="face-unlock"
KEYRING_USERNAME="password"

notify() {
  local title="$1"
  local body="$2"
  if command -v notify-send >/dev/null 2>&1; then
    notify-send "$title" "$body" || true
  fi
}

show_error() {
  local title="$1"
  local body="$2"
  if command -v zenity >/dev/null 2>&1; then
    zenity --error --title="$title" --width=520 --text="$body" || true
  fi
  notify "$title" "$body"
  printf '%s\n' "$title: $body" >&2
}

show_info() {
  local title="$1"
  local body="$2"
  notify "$title" "$body"
  printf '%s\n' "$title: $body"
}

confirm_dialog() {
  local title="$1"
  local body="$2"
  if command -v zenity >/dev/null 2>&1; then
    zenity --question --title="$title" --width=520 --text="$body"
    return $?
  fi
  return 1
}

prompt_password() {
  local prompt_title="$1"
  local prompt_text="$2"
  if ! command -v zenity >/dev/null 2>&1; then
    show_error "Face Unlock" "缺少 zenity，无法弹出密码输入框。请先安装 zenity。"
    return 1
  fi
  zenity --password --title="$prompt_title" --text="$prompt_text"
}

get_keyring_password() {
  python3 - "$KEYRING_SERVICE" "$KEYRING_USERNAME" <<'PY'
import keyring
import sys
value = keyring.get_password(sys.argv[1], sys.argv[2]) or ""
print(value, end="")
PY
}

store_keyring_password() {
  local password="$1"
  python3 - "$KEYRING_SERVICE" "$KEYRING_USERNAME" "$password" <<'PY'
import keyring
import sys
keyring.set_password(sys.argv[1], sys.argv[2], sys.argv[3])
PY
}

ensure_keyring_password() {
  local current
  current="$(get_keyring_password)"
  if [[ -n "$current" ]]; then
    return 0
  fi

  local first second
  first="$(prompt_password "Face Unlock" "首次启用需要保存锁屏密码到系统 keyring。请输入密码：")" || return 1
  [[ -n "$first" ]] || { show_error "Face Unlock" "未输入密码，已取消启用。"; return 1; }

  second="$(prompt_password "Face Unlock" "请再次输入密码以确认：")" || return 1
  [[ "$first" == "$second" ]] || { show_error "Face Unlock" "两次输入的密码不一致，未保存。"; return 1; }

  if ! store_keyring_password "$first"; then
    show_error "Face Unlock" "写入系统 keyring 失败。"
    return 1
  fi
}

run_install() {
  local output
  if ! output="$("$SCRIPT_DIR/install_service.sh" 2>&1)"; then
    show_error "Face Unlock 安装失败" "$output"
    return 1
  fi
}

run_uninstall() {
  local output
  if ! output="$("$SCRIPT_DIR/uninstall_service.sh" 2>&1)"; then
    show_error "Face Unlock 移除失败" "$output"
    return 1
  fi
}

service_status() {
  if [[ ! -f "$SERVICE_FILE" ]]; then
    printf 'missing\n'
    return 0
  fi

  local active enabled
  active="inactive"
  enabled="disabled"

  if systemctl --user is-active "$SERVICE_NAME" >/dev/null 2>&1; then
    active="active"
  fi
  if systemctl --user is-enabled "$SERVICE_NAME" >/dev/null 2>&1; then
    enabled="enabled"
  fi

  printf '%s-%s\n' "$active" "$enabled"
}

enable_service() {
  ensure_keyring_password || return 1
  run_install || return 1

  local output
  if ! output="$(systemctl --user daemon-reload 2>&1)"; then
    show_error "Face Unlock" "$output"
    return 1
  fi
  if ! output="$(systemctl --user enable "$SERVICE_NAME" 2>&1)"; then
    show_error "Face Unlock 启用失败" "$output"
    return 1
  fi
  if ! output="$(systemctl --user restart "$SERVICE_NAME" 2>&1)"; then
    show_error "Face Unlock 启动失败" "$output"
    return 1
  fi

  show_info "Face Unlock" "已启用并启动。重启电脑并重新进入桌面后也会自动运行。"
}

disable_service() {
  local output
  if systemctl --user is-active "$SERVICE_NAME" >/dev/null 2>&1; then
    if ! output="$(systemctl --user stop "$SERVICE_NAME" 2>&1)"; then
      show_error "Face Unlock 停止失败" "$output"
      return 1
    fi
  fi

  if systemctl --user is-enabled "$SERVICE_NAME" >/dev/null 2>&1; then
    if ! output="$(systemctl --user disable "$SERVICE_NAME" 2>&1)"; then
      show_error "Face Unlock 禁用失败" "$output"
      return 1
    fi
  fi

  show_info "Face Unlock" "已停止并禁用。当前不会运行，重启后也不会自动启动。"
}

remove_service() {
  if ! confirm_dialog "Face Unlock 移除" "将停止并禁用服务，删除桌面快捷入口和 user service 文件。\n\n仓库目录会保留，系统 keyring 中的密码也会保留。\n\n确定继续吗？"; then
    notify "Face Unlock" "已取消移除。"
    return 0
  fi

  run_uninstall || return 1
  show_info "Face Unlock" "已移除快捷入口和服务集成。仓库目录与 keyring 密码仍保留。"
}

case "${1:-}" in
  enable)
    enable_service
    ;;
  disable)
    disable_service
    ;;
  remove)
    remove_service
    ;;
  status)
    service_status
    ;;
  *)
    cat <<'EOF'
Usage:
  face_unlock_ctl.sh enable
  face_unlock_ctl.sh disable
  face_unlock_ctl.sh remove
  face_unlock_ctl.sh status
EOF
    exit 1
    ;;
esac
