"""One versioned, atomic user-settings file. No machine-specific data in git."""

import copy, fcntl, json, os, tempfile
from .common import CONFIG

DEFAULTS = {
    "version": 1,
    "bar": {
        "height": 38,
        "compact": False,
        "title": True,
        "weather": True,
        "network": True,
        "audio": True,
        "tray": True,
        "clock": True,
        "battery": True,
    },
    "outputs": {},
    "dock": {
        "enabled": True,
        "size": 38,
        "pins": ["kitty.desktop", "firefox.desktop", "org.kde.dolphin.desktop"],
    },
    "weather": {
        "city": "Tallinn",
        "latitude": 59.437,
        "longitude": 24.7536,
        "unit": "celsius",
    },
    "power": {"automatic": True, "ac": "balanced", "battery": "power-saver"},
    "presentation": False,
}
PATH = CONFIG / "hyprnerd/settings.json"


def atomic(path, value):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        name = handle.name
    os.chmod(name, 0o600)
    os.replace(name, path)


def load():
    result = copy.deepcopy(DEFAULTS)
    try:
        data = json.loads(PATH.read_text())
        if data.get("version") != 1:
            raise ValueError("設定バージョンが未対応です")
        for k in result:
            if k in data:
                if isinstance(result[k], dict):
                    result[k].update(data[k])
                else:
                    result[k] = data[k]
    except FileNotFoundError:
        pass
    return result


def change(key, value):
    PATH.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with PATH.with_suffix(".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = load()
        if key.startswith("outputs."):
            output = key[8:]
            if (
                not output
                or len(output) > 128
                or not isinstance(value, dict)
                or set(value) - {"bar", "dock"}
                or any(type(v) != bool for v in value.values())
            ):
                raise ValueError("画面設定が不正です")
            data["outputs"][output] = value
        else:
            parts = key.split(".")
            if (
                len(parts) != 2
                or parts[0] not in DEFAULTS
                or not isinstance(DEFAULTS[parts[0]], dict)
                or parts[1] not in DEFAULTS[parts[0]]
            ):
                raise ValueError("設定項目が不正です")
            section, name = parts
            expected = DEFAULTS[section][name]
            if type(expected) == bool and type(value) != bool:
                raise ValueError("真偽値が必要です")
            if key == "bar.height" and (type(value) != int or not 30 <= value <= 54):
                raise ValueError("高さは30〜54です")
            if key == "dock.size" and (type(value) != int or not 24 <= value <= 64):
                raise ValueError("サイズは24〜64です")
            if (
                section == "power"
                and name != "automatic"
                and value not in ("balanced", "power-saver", "performance")
            ):
                raise ValueError("電源モードが不正です")
            if key == "dock.pins" and (
                not isinstance(value, list)
                or len(value) > 20
                or any(
                    not isinstance(x, str) or "/" in x or not x.endswith(".desktop")
                    for x in value
                )
            ):
                raise ValueError("アプリ一覧が不正です")
            if key == "weather.unit" and value not in ("celsius", "fahrenheit"):
                raise ValueError("単位が不正です")
            if key == "weather.city" and (
                not isinstance(value, str) or not 1 <= len(value) <= 120
            ):
                raise ValueError("都市名が必要です")
            if key == "weather.latitude" and (
                not isinstance(value, (int, float)) or not -90 <= value <= 90
            ):
                raise ValueError("緯度が不正です")
            if key == "weather.longitude" and (
                not isinstance(value, (int, float)) or not -180 <= value <= 180
            ):
                raise ValueError("経度が不正です")
            data[section][name] = value
        atomic(PATH, data)
        return data
