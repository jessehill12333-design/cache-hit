# cache-hit Tray Agent Rules

## Purpose
System-tray indicator that displays opencode cache hit/miss percentages and token counts for the current session and weekly averages.

## Key Files
- `run.sh` — stable entry point; manages start/stop/restart of the tray service
- `cache_hit_tray.py` — the Qt 6 system tray application
- `desktop/cache-hit.desktop` — desktop launcher (Terminal=false)
- `~/.config/autostart/cache-hit.desktop` — autostart symlink

## Data Sources
- Weekly stats: parses `opencode stats --days 7` CLI output
- Current session: queries `~/.local/share/opencode/opencode.db` SQLite DB (most recent session)
- Cache hit % = cache_read / (cache_read + tokens_input) * 100
- Cache miss % = 100 - cache_hit%

## Conventions
- Keep refresh interval at 30 seconds
- Tooltip format: Current session stats then weekly averages
- Use PySide6 `QSystemTrayIcon` so KDE Plasma Wayland receives a native
  StatusNotifierItem, including panel hover and native tooltip support.
