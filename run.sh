#!/usr/bin/env bash
# Record only this top-level parent; nested run.sh calls inherit the guard.
# shellcheck source=/dev/null
source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)/_code/_maintenance/record-script-usage.sh"
set -euo pipefail

REPO_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT="$REPO_ROOT/opencode_go_cost_tray.py"
APP_DIR="$HOME/.local/share/applications"
AUTOSTART_DIR="$HOME/.config/autostart"
APP_DESKTOP="$APP_DIR/opencode-go-cost.desktop"
AUTOSTART_DESKTOP="$AUTOSTART_DIR/opencode-go-cost.desktop"
SERVICE='app-opencode\x2dgo\x2dcost@autostart.service'

usage() {
    cat <<'EOF'
Usage: ./run.sh COMMAND

Commands:
  start     Start the opencode-go-cost tray service
  stop      Stop the opencode-go-cost tray service
  restart   Restart the opencode-go-cost tray service
  status    Show the opencode-go-cost tray service state
  run       Run the tray in the foreground (Ctrl-C to quit)
  install   Install the user launcher and autostart
  help      Show this help

The tray monitors opencode usage cost and cache hit/miss rates using opencode
stats and the opencode SQLite database. It shows current session data and
weekly and monthly averages in the system tray tooltip.
EOF
}

ensure_script_deps() {
    python3 -c "from PySide6 import QtCore, QtWidgets, QtSvg" 2>/dev/null && return
    echo "ERROR: PySide6 (Qt 6) is required but not available." >&2
    echo "Install the distribution's Python PySide6/Qt 6 package, then retry." >&2
    exit 1
}

install_launcher() {
    ensure_script_deps
    mkdir -p "$APP_DIR" "$AUTOSTART_DIR"

    cat > "$APP_DESKTOP" <<EOF
[Desktop Entry]
Type=Application
Name=Opencode Go Cost
Comment=Monitor Opencode Go usage cost and cache hit/miss rates in the system tray
Exec=$SCRIPT
Path=$REPO_ROOT
Terminal=false
Categories=Utility;Monitor;System;
StartupNotify=false
StartupWMClass=opencode-go-cost
X-KDE-Trusted=true
EOF
    cp "$APP_DESKTOP" "$AUTOSTART_DESKTOP"
    desktop-file-validate "$APP_DESKTOP" 2>/dev/null || true
    update-desktop-database "$APP_DIR" 2>/dev/null || true
    systemctl --user daemon-reload 2>/dev/null || true
    echo "Launcher installed."
}

start_tray() {
    install_launcher
    systemctl --user start "$SERVICE" 2>/dev/null || {
        echo "Starting tray in foreground (systemd user service not available)..."
        exec python3 "$SCRIPT"
    }
    echo "Opencode Go Cost tray started."
}

stop_tray() {
    systemctl --user stop "$SERVICE" 2>/dev/null || true
    echo "Opencode Go Cost tray stopped."
}

restart_tray() {
    stop_tray
    sleep 1
    start_tray
}

case "${1:-run}" in
    start)
        start_tray
        ;;
    stop)
        stop_tray
        ;;
    restart)
        restart_tray
        ;;
    status)
        exec systemctl --user status "$SERVICE" --no-pager 2>/dev/null || \
            echo "Not running (systemd user service not available)"
        ;;
    run)
        ensure_script_deps
        exec python3 "$SCRIPT"
        ;;
    install)
        install_launcher
        ;;
    help|--help|-h)
        usage
        ;;
    *)
        printf 'ERROR: unknown command: %s\n\n' "$1" >&2
        usage >&2
        exit 2
        ;;
esac
