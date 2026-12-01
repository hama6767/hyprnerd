import pathlib
from .common import read, number


def battery_status(root=pathlib.Path("/sys/class/power_supply")):
    batteries = []
    for path in sorted(root.glob("*")):
        if (
            read(path / "type") != "Battery"
            or read(path / "scope") == "Device"
            or read(path / "present", "1") == "0"
        ):
            continue
        capacity = number(path / "capacity")
        now, full = number(path / "energy_now"), number(path / "energy_full")
        power = number(path / "power_now")
        if now is None or full is None:
            charge, total, voltage = (
                number(path / "charge_now"),
                number(path / "charge_full"),
                number(path / "voltage_now"),
            )
            if charge is not None and total and voltage:
                now, full = charge * voltage / 1e6, total * voltage / 1e6
                current = number(path / "current_now")
                if current is not None:
                    power = current * voltage / 1e6
        power = abs(power) if power is not None else None
        design = number(path / "energy_full_design")
        if design is None:
            design = number(path / "charge_full_design")
            actual_full = number(path / "charge_full")
        else:
            actual_full = full
        health = round(100 * actual_full / design) if actual_full and design else None
        threshold = number(path / "charge_control_end_threshold")
        if capacity is None and now is not None and full:
            capacity = 100 * now / full
        batteries.append(
            {
                "name": path.name,
                "percent": (
                    None if capacity is None else round(max(0, min(100, capacity)))
                ),
                "health": health,
                "threshold": threshold,
                "cycles": number(path / "cycle_count"),
                "status": read(path / "status", "Unknown"),
                "energy": now,
                "full": full,
                "power": power,
            }
        )
    if not batteries:
        return {"present": False, "percent": None, "devices": []}
    known = [b["percent"] for b in batteries if b["percent"] is not None]
    if all(b["energy"] is not None and b["full"] and b["full"] > 0 for b in batteries):
        percent = round(
            100
            * sum(b["energy"] for b in batteries)
            / sum(b["full"] for b in batteries)
        )
    else:
        percent = round(sum(known) / len(known)) if known else None
    charging = any(b["status"] == "Charging" for b in batteries)
    discharging = any(b["status"] == "Discharging" for b in batteries)
    minutes = None
    if all(
        b["power"] and b["power"] > 0 and b["energy"] is not None and b["full"]
        for b in batteries
    ):
        energy = sum(
            b["full"] - b["energy"] if charging else b["energy"] for b in batteries
        )
        minutes = round(60 * energy / sum(b["power"] for b in batteries))
    return {
        "present": True,
        "percent": None if percent is None else max(0, min(100, percent)),
        "charging": charging,
        "discharging": discharging,
        "minutes": minutes,
        "status": "充電中" if charging else "使用中" if discharging else "電源接続",
        "devices": batteries,
        "critical": discharging and percent is not None and percent <= 10,
    }
