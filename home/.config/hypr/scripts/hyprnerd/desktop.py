import json
from .common import *
from WorkspaceOverview import collect, group_number
from MonitorIndicator import monitor_label


def query(name):
    return json.loads(command(["hyprctl", "-j", name], "{}"))


def monitor_groups(workspaces, windows, monitor):
    return collect(
        [w for w in workspaces if w.get("monitor") == monitor["name"]],
        [w for w in windows if w.get("monitor") == monitor["id"]],
        group_number(monitor.get("activeWorkspace", {})) or 1,
    )


def desktop_status():
    monitors, windows, workspaces = (
        query("monitors"),
        query("clients"),
        query("workspaces"),
    )
    if not isinstance(monitors, list):
        return {"connected": False, "monitors": [], "groups": [], "current": 1}
    monitors = sorted(
        (
            m
            for m in monitors
            if not m.get("disabled") and m.get("mirrorOf") in (None, "", "none", -1)
        ),
        key=lambda m: (m["x"], m["y"], m["name"]),
    )
    active = next((m for m in monitors if m.get("focused")), {})
    current = group_number(active.get("activeWorkspace", {})) or 1
    groups = collect(workspaces, windows, current)
    titles = {
        m["name"]: next(
            (
                w.get("title", "")
                for w in windows
                if w.get("monitor") == m["id"] and w.get("focusHistoryID") == 0
            ),
            "",
        )
        for m in monitors
    }
    for group in groups:
        group["windows"] = [
            {
                "address": w["address"],
                "title": w.get("title", ""),
                "app": w.get("class", ""),
                "output": next(
                    (m["name"] for m in monitors if m["id"] == w.get("monitor")), ""
                ),
                "at": w.get("at", []),
                "size": w.get("size", []),
                "floating": w.get("floating", False),
            }
            for w in windows
            if group_number(w.get("workspace", {})) == group["id"]
            and w.get("mapped") is not False
        ]
    # Retain saved per-layout bar output restrictions when switching renderers.
    try:
        layout = json.loads(
            read(RUNTIME / "kooldots-display-profiles/active-layout.json", "{}")
        )
        rule = layout.get("waybar", {})
        mode = rule.get("mode", "all")
        primary = next(
            (
                m.get("port")
                for m in layout.get("monitors", [])
                if m.get("identity") == layout.get("primary")
            ),
            None,
        )
        selected = {
            m.get("port")
            for m in layout.get("monitors", [])
            if m.get("identity") in rule.get("outputs", [])
            or m.get("port") in rule.get("outputs", [])
        }
    except (ValueError, TypeError):
        mode, primary, selected = "all", None, set()
    return {
        "connected": True,
        "current": current,
        "groups": groups,
        "mode": read(HOME / ".local/state/hyprnerd/window-mode", "tiling"),
        "scope": read(STATE / "workspace-scope", "all"),
        "layout": read(STATE / "layout-mode", "dwindle"),
        "monitors": [
            {
                "name": m["name"],
                "x": m["x"],
                "y": m["y"],
                "width": m["width"] / m.get("scale", 1),
                "height": m["height"] / m.get("scale", 1),
                "label": monitor_label(i + 1),
                "focused": m.get("focused", False),
                "current": group_number(m.get("activeWorkspace", {})) or 1,
                "groups": monitor_groups(workspaces, windows, m),
                "title": titles[m["name"]],
                "showBar": mode == "all"
                or (mode == "primary" and m["name"] == primary)
                or (mode == "selected" and m["name"] in selected),
            }
            for i, m in enumerate(monitors)
        ],
    }
