"""Private work sets: desktop entry IDs and normalized geometry, never window titles."""

import fcntl, json, math, re, subprocess, time, uuid
from .common import STATE
from .settings import atomic
from .desktop import query
from . import apps
from WorkspaceOverview import group_number

DIRECTORY = STATE / "worksets"


def path(identifier):
    if not isinstance(identifier, str) or not re.fullmatch(r"[a-f0-9]{32}", identifier):
        raise ValueError("作業セットIDが不正です")
    return DIRECTORY / (identifier + ".json")


def listing():
    result = []
    for p in sorted(DIRECTORY.glob("*.json")):
        try:
            data = json.loads(p.read_text())
            validate(data)
            result.append(data)
        except (OSError, ValueError, TypeError, KeyError):
            continue
    return sorted(result, key=lambda p: p["name"])


def identity(m):
    return [m.get(k, "") for k in ("make", "model", "serial")]


def geometry(m):
    scale = m.get("scale", 1) or 1
    width, height = m.get("width", 1920) / scale, m.get("height", 1080) / scale
    if m.get("transform", 0) in (1, 3, 5, 7):
        width, height = height, width
    return max(1, width), max(1, height)


def capture(name):
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
        raise ValueError("作業セット名は1〜80文字です")
    monitors = query("monitors")
    windows = query("clients")
    entries = apps.catalog()
    rows = []
    for w in windows:
        group = group_number(w.get("workspace", {}))
        if (
            not group
            or w.get("mapped") is False
            or w.get("pinned")
            or w.get("class") == "kitty-dropterm"
        ):
            continue
        m = next((m for m in monitors if m["id"] == w["monitor"]), None)
        if not m:
            continue
        width, height = geometry(m)
        entry = apps.match(w.get("initialClass") or w.get("class", ""), entries)
        rows.append(
            {
                "app": entry["id"] if entry else "",
                "class": w.get("initialClass") or w.get("class", ""),
                "output": m["name"],
                "identity": identity(m),
                "group": group,
                "floating": bool(w.get("floating")),
                "rect": [
                    (w["at"][0] - m["x"]) / width,
                    (w["at"][1] - m["y"]) / height,
                    w["size"][0] / width,
                    w["size"][1] / height,
                ],
            }
        )
    result = {
        "version": 1,
        "id": uuid.uuid4().hex,
        "name": name.strip(),
        "windows": rows,
        "updated": time.time(),
    }
    save(result)
    return result


def validate(data):
    path(data["id"])
    if (
        data.get("version") != 1
        or not isinstance(data.get("name"), str)
        or not 1 <= len(data["name"]) <= 80
    ):
        raise ValueError("作業セットの形式が不正です")
    if not isinstance(data.get("windows"), list) or len(data["windows"]) > 100:
        raise ValueError("ウィンドウ数は100までです")
    for w in data["windows"]:
        if (
            not isinstance(w.get("app"), str)
            or "/" in w["app"]
            or (w["app"] and not w["app"].endswith(".desktop"))
        ):
            raise ValueError("アプリIDが不正です")
        if not isinstance(w.get("class"), str) or len(w["class"]) > 256:
            raise ValueError("ウィンドウクラスが不正です")
        if not isinstance(w.get("output"), str) or not re.fullmatch(
            r"[A-Za-z0-9_.-]+", w["output"]
        ):
            raise ValueError("モニター名が不正です")
        if type(w.get("group")) != int or not 1 <= w["group"] <= 2147483647:
            raise ValueError("ワークスペースが不正です")
        if type(w.get("floating")) != bool:
            raise ValueError("配置モードが不正です")
        if (
            not isinstance(w.get("identity"), list)
            or len(w["identity"]) != 3
            or any(not isinstance(x, str) for x in w["identity"])
        ):
            raise ValueError("モニター識別情報が不正です")
        if (
            not isinstance(w.get("rect"), list)
            or len(w["rect"]) != 4
            or any(
                type(v) not in (int, float) or not math.isfinite(v) or not -5 <= v <= 5
                for v in w["rect"]
            )
        ):
            raise ValueError("配置座標が不正です")
    return data


def save(data):
    validate(data)
    data["updated"] = time.time()
    atomic(path(data["id"]), data)


def remove(identifier):
    p = path(identifier)
    if p.exists():
        trash = DIRECTORY / "trash"
        trash.mkdir(parents=True, exist_ok=True, mode=0o700)
        p.replace(trash / (str(time.time_ns()) + "-" + p.name))


def output_for(row, monitors):
    matching = [
        m for m in monitors if identity(m) == row["identity"] and any(row["identity"])
    ]
    return (
        next((m for m in matching if m["name"] == row["output"]), None)
        or (matching[0] if len(matching) == 1 else None)
        or next((m for m in monitors if m["name"] == row["output"]), None)
        or next((m for m in monitors if m.get("focused")), monitors[0])
    )


def place(value):
    address = value["address"]
    output = value["output"]
    group = value["group"]
    if (
        not re.fullmatch(r"0x[0-9a-fA-F]+", address)
        or not re.fullmatch(r"[A-Za-z0-9_.-]+", output)
        or type(group) != int
        or not 1 <= group <= 2147483647
    ):
        raise ValueError("移動先が不正です")
    rect = value.get("rect")
    floating = value.get("floating")
    extra = ""
    if floating is not None:
        if type(floating) != bool:
            raise ValueError("配置モードが不正です")
        extra = "," + str(floating).lower()
        if rect is not None:
            if len(rect) != 4 or any(
                type(v) not in (int, float) or not math.isfinite(v) or not -5 <= v <= 5
                for v in rect
            ):
                raise ValueError("座標が不正です")
            extra += ",{" + ",".join(str(v) for v in rect) + "}"
    code = f'HYPRNERD_DESKTOP.place("{address}",{group},"{output}"{extra})'
    result = subprocess.run(
        ["hyprctl", "eval", code], check=True, capture_output=True, text=True, timeout=5
    )
    if "error" in result.stdout.lower():
        raise RuntimeError(result.stdout.strip())


def restore(identifier):
    data = validate(json.loads(path(identifier).read_text()))
    monitors = query("monitors")
    if not monitors:
        raise ValueError("モニターが接続されていません")
    used = set()
    missing = []
    placed = 0
    DIRECTORY.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (DIRECTORY / ".restore.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("別の作業セットを復元中です")
        for row in data["windows"]:

            def find():
                return next(
                    (
                        w
                        for w in query("clients")
                        if w.get("address") not in used
                        and (w.get("initialClass") or w.get("class", "")).casefold()
                        == row["class"].casefold()
                        and group_number(w.get("workspace", {}))
                    ),
                    None,
                )

            window = find()
            if window is None and row["app"]:
                apps.launch(row["app"])
                deadline = time.monotonic() + 12
                while time.monotonic() < deadline and window is None:
                    time.sleep(0.2)
                    window = find()
            if window is None:
                missing.append(row["class"])
                continue
            used.add(window["address"])
            monitor = output_for(row, monitors)
            place({**row, "address": window["address"], "output": monitor["name"]})
            placed += 1
    return {"placed": placed, "missing": missing}
