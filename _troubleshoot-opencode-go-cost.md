# opencode-go-cost — troubleshooting log

This file contains the troubleshooting history formerly embedded in the repository README.

## Resolved issues


### KDE Wayland tray tooltip and panel hover

**Status:** FIXED 2026-07-25

**Symptom:** The Cache Hit icon could appear without its cache statistics
tooltip, and Plasma did not consistently recognize hover over the panel icon.

**Root cause:** The tray used deprecated GTK `StatusIcon`/XEmbed behavior and
forced `GDK_BACKEND=x11`, bypassing KDE Wayland's native StatusNotifierItem
protocol.

**Fix:** Replaced the GTK tray with Qt 6 `QSystemTrayIcon`, set the complete
cache summary through `setToolTip()`, and removed the X11 backend override from
the launcher. Plasma now owns the tray item and its hover presentation.

**Verify:** Run `python3 -m py_compile opencode_go_cost_tray.py`, validate both desktop
files, restart the launcher, confirm one `opencode_go_cost_tray.py` process, and verify
the registered `StatusNotifierItem` exposes the current cache summary.

### High-contrast yellow tray badge

**Status:** FIXED 2026-07-25

**Symptom:** The yellow cache-state badge was too light against the panel and
its white `CH` text was difficult to read at tray size.

**Fix:** Changed the yellow background from `#f5a623` to the darker `#9a6700`,
while retaining the black outline and white text.

### Opencode Go title and monthly tooltip stats

**Status:** FIXED 2026-07-25

**Fix:** Renamed the launcher and tooltip title to **Opencode Go Cache Hit**
and added 30-day Monthly cache hit, miss, token, session, and cost statistics
below the Weekly section.

### Prior session cache statistics missing from tooltip

**Status:** FIXED 2026-07-25

**Shortcut:** `/OS-keep/tumble-shortcut/system/opencode-go-cost.desktop`

**Symptom:** The tooltip showed only the current session and did not show the
cache statistics for the two sessions immediately before it.

**Root cause:** The SQLite query selected only one row from `session`.

**Fix:** The tray now selects the three newest rows by `time_created DESC` and
renders them as **Current session**, **Prior session**, and **Second prior
session**, each with cache hit/miss, read/write, input/output, and cost data.

**Verify:** Confirm the live `StatusNotifierItem` tooltip contains all three
session labels, run `python3 -m py_compile opencode_go_cost_tray.py`, and run
`./validate-all.sh` from the Tumble Scripts root.
