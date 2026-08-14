#!/usr/bin/env python3
"""KDE-friendly tray indicator for Opencode Go cache hit/miss rates."""

import re
import sqlite3
import subprocess
import sys
import threading
from pathlib import Path

from PySide6 import QtCore, QtGui, QtSvg, QtWidgets


OPENCODE_DB = Path.home() / ".local/share/opencode/opencode.db"
REFRESH_INTERVAL = 30
APP_TITLE = "Opencode Go Cache Hit"

GREEN = "#146428"
YELLOW = "#9a6700"
RED = "#8b0000"
GREY = "#4b5563"


def make_icon_svg(text, bg_color):
    """Return a small, readable badge for Plasma's tray area."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">'
        f'<rect x="2" y="2" width="28" height="28" rx="5" fill="{bg_color}" stroke="#000" stroke-width="2"/>'
        f'<text x="16" y="21" text-anchor="middle" font-family="sans-serif" '
        f'font-size="11" font-weight="900" fill="#fff">{text}</text>'
        "</svg>"
    )


def svg_to_icon(svg_text, size=64):
    renderer = QtSvg.QSvgRenderer(QtCore.QByteArray(svg_text.encode("utf-8")))
    pixmap = QtGui.QPixmap(size, size)
    pixmap.fill(QtCore.Qt.GlobalColor.transparent)
    painter = QtGui.QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return QtGui.QIcon(pixmap)


ICON_CACHE = {}


def get_icon(key):
    if key not in ICON_CACHE:
        colours = {"green": GREEN, "yellow": YELLOW, "red": RED, "grey": GREY}
        ICON_CACHE[key] = svg_to_icon(make_icon_svg("CH", colours[key]))
    return ICON_CACHE[key]


def fmt_num(n):
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.2f}B"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


def parse_num(s):
    s = s.strip().replace(",", "")
    if s.endswith("B"):
        return int(float(s[:-1]) * 1_000_000_000)
    if s.endswith("M"):
        return int(float(s[:-1]) * 1_000_000)
    if s.endswith("K"):
        return int(float(s[:-1]) * 1_000)
    return int(float(s))


def parse_val(output, label):
    match = re.search(rf"{re.escape(label)}\s+([\d.]+[KMB]?)", output)
    return parse_num(match.group(1)) if match else 0


def calc_rate(cached, total):
    return round(cached / total * 100, 1) if total else 0.0


def fetch_stats(days):
    try:
        result = subprocess.run(
            ["opencode", "stats", "--days", str(days)],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return {}

    output = result.stdout
    cost_match = re.search(r"Total Cost\s+[$]?([\d.]+)", output)
    return {
        "sessions": parse_val(output, "Sessions"),
        "cache_read": parse_val(output, "Cache Read"),
        "cache_write": parse_val(output, "Cache Write"),
        "input": parse_val(output, "Input"),
        "output": parse_val(output, "Output"),
        "cost": cost_match.group(1) if cost_match else "0",
    }


def fetch_weekly():
    return fetch_stats(7)


def fetch_monthly():
    return fetch_stats(30)


def fetch_sessions(limit=3):
    if not OPENCODE_DB.exists():
        return []
    try:
        with sqlite3.connect(str(OPENCODE_DB)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT model, tokens_input, tokens_output,
                       tokens_cache_read, tokens_cache_write, cost
                FROM session ORDER BY time_created DESC LIMIT ?
                """
                , (limit,)
            ).fetchall()
            return [dict(row) for row in rows]
    except (OSError, sqlite3.Error):
        return []


def session_block(title, session):
    """Format one session's cache statistics for the native tooltip."""
    if not session:
        return f"{title}\n  No session data available"

    session_cache_read = session.get("tokens_cache_read") or 0
    session_cache_write = session.get("tokens_cache_write") or 0
    session_input = session.get("tokens_input") or 0
    session_output = session.get("tokens_output") or 0
    session_cost = session.get("cost") or 0
    model = (session.get("model") or "unknown").split("/")[-1]
    session_hit = calc_rate(session_cache_read, session_cache_read + session_input)
    session_miss = round(100 - session_hit, 1)

    return (
        f"{title} ({model})\n"
        f"  Cache Hit: {session_hit}%  Miss: {session_miss}%\n"
        f"  Read: {fmt_num(session_cache_read)}  Write: {fmt_num(session_cache_write)}\n"
        f"  Input: {fmt_num(session_input)}  Output: {fmt_num(session_output)}\n"
        f"  Cost: ${float(session_cost):.4f}"
    )


def build_summary(sessions, weekly, monthly):
    """Build the plain-text native Plasma tooltip and menu status text."""
    current = sessions[0] if sessions else None
    session_blocks = [
        session_block("Current session", current),
        session_block("Prior session", sessions[1] if len(sessions) > 1 else None),
        session_block(
            "Second prior session", sessions[2] if len(sessions) > 2 else None
        ),
    ]

    weekly_cache_read = weekly.get("cache_read", 0)
    weekly_input = weekly.get("input", 0)
    weekly_hit = calc_rate(weekly_cache_read, weekly_cache_read + weekly_input)
    weekly_miss = round(100 - weekly_hit, 1)

    monthly_cache_read = monthly.get("cache_read", 0)
    monthly_input = monthly.get("input", 0)
    monthly_hit = calc_rate(monthly_cache_read, monthly_cache_read + monthly_input)
    monthly_miss = round(100 - monthly_hit, 1)

    return "\n\n".join(
        [
            APP_TITLE,
            *session_blocks,
            "\n".join(
                [
                    f"Weekly (7d, {weekly.get('sessions', 0)} sessions)",
                    f"  Cache Hit: {weekly_hit}%  Miss: {weekly_miss}%",
                    f"  Read: {fmt_num(weekly_cache_read)}  Write: {fmt_num(weekly.get('cache_write', 0))}",
                    f"  Input: {fmt_num(weekly_input)}  Output: {fmt_num(weekly.get('output', 0))}",
                    f"  Cost: ${float(weekly.get('cost', '0')):.4f}",
                ]
            ),
            "\n".join(
                [
                    f"Monthly (30d, {monthly.get('sessions', 0)} sessions)",
                    f"  Cache Hit: {monthly_hit}%  Miss: {monthly_miss}%",
                    f"  Read: {fmt_num(monthly_cache_read)}  Write: {fmt_num(monthly.get('cache_write', 0))}",
                    f"  Input: {fmt_num(monthly_input)}  Output: {fmt_num(monthly.get('output', 0))}",
                    f"  Cost: ${float(monthly.get('cost', '0')):.4f}",
                ]
            ),
        ]
    )


class CacheHitTray(QtCore.QObject):
    update_ready = QtCore.Signal(object)

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.refresh_in_flight = False

        self.tray = QtWidgets.QSystemTrayIcon(app)
        self.tray.setIcon(get_icon("grey"))
        self.tray.setToolTip(f"{APP_TITLE}\nLoading cache statistics…")

        self.menu = QtWidgets.QMenu()
        self.status_action = self.menu.addAction("Loading cache statistics…")
        self.status_action.setEnabled(False)
        self.menu.addSeparator()
        self.menu.addAction("Refresh", self.refresh)
        self.menu.addAction(
            "Open OpenCode",
            lambda: subprocess.Popen(
                ["opencode"],
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            ),
        )
        self.menu.addSeparator()
        self.menu.addAction("Restart Script", self.restart)
        self.menu.addAction("Quit Script", self.app.quit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._on_activated)

        # Show only after the icon and initial native tooltip are ready. Plasma
        # then registers this as a StatusNotifierItem instead of an XEmbed/X11
        # window, so panel hover and the tooltip both work on KDE Wayland.
        self.tray.show()

        self.update_ready.connect(
            self._apply_update, QtCore.Qt.ConnectionType.QueuedConnection
        )
        self.timer = QtCore.QTimer(app)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(REFRESH_INTERVAL * 1000)
        self.refresh()

    def refresh(self):
        if self.refresh_in_flight:
            return True
        self.refresh_in_flight = True

        def task():
            try:
                weekly = fetch_weekly()
                monthly = fetch_monthly()
                sessions = fetch_sessions()
                summary = build_summary(sessions, weekly, monthly)
                if sessions:
                    session = sessions[0]
                    hit = calc_rate(
                        session.get("tokens_cache_read") or 0,
                        (session.get("tokens_cache_read") or 0)
                        + (session.get("tokens_input") or 0),
                    )
                else:
                    hit = calc_rate(
                        weekly.get("cache_read", 0),
                        weekly.get("cache_read", 0) + weekly.get("input", 0),
                    )
                key = "green" if hit >= 90 else ("yellow" if hit >= 50 else "red")
                self.update_ready.emit({"summary": summary, "icon": key})
            except (OSError, ValueError, TypeError, sqlite3.Error) as error:
                self.update_ready.emit(
                    {
                        "summary": f"{APP_TITLE}\nUnable to read cache statistics:\n{error}",
                        "icon": "grey",
                    }
                )

        threading.Thread(target=task, daemon=True).start()
        return True

    @QtCore.Slot(object)
    def _apply_update(self, update):
        self.refresh_in_flight = False
        summary = update["summary"]
        self.tray.setIcon(get_icon(update["icon"]))
        self.tray.setToolTip(summary)
        self.status_action.setText(summary.split("\n", 2)[0:2][-1])

    def restart(self):
        script = Path(__file__).with_name("run.sh")
        self.tray.hide()
        self.app.processEvents()
        self.app.quit()
        subprocess.Popen([str(script), "run"], start_new_session=True)

    def _on_activated(self, reason):
        # KDE/Wayland owns the native right-click context menu. A manually
        # popped QMenu on Wayland has no transient input parent and can flash
        # or fail to grab input. Keep the left-click convenience on X11 only.
        if (
            reason == QtWidgets.QSystemTrayIcon.ActivationReason.Trigger
            and QtGui.QGuiApplication.platformName() != "wayland"
        ):
            self.tray.contextMenu().popup(QtGui.QCursor.pos())


def main():
    app = QtWidgets.QApplication(sys.argv)
    app.setApplicationName("cache-hit")
    app.setQuitOnLastWindowClosed(False)
    if not QtWidgets.QSystemTrayIcon.isSystemTrayAvailable():
        print("System tray is not available in this session.", file=sys.stderr)
        return 1
    app.cache_hit_tray = CacheHitTray(app)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
