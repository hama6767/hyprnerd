from .common import *
from .hardware import battery_status


class SystemSampler:
    def __init__(self):
        self.cpu = None
        self.last_notice = False

    def sample(self, notify=True):
        values = [int(v) for v in read("/proc/stat").splitlines()[0].split()[1:]]
        total, idle = sum(values[:8]), sum(values[3:5])
        cpu = (
            0
            if self.cpu is None or total == self.cpu[0]
            else round(100 * (1 - (idle - self.cpu[1]) / (total - self.cpu[0])))
        )
        self.cpu = total, idle
        memory = dict(re.findall(r"^(\w+):\s+(\d+)", read("/proc/meminfo"), re.M))
        ram = round(
            100
            * (
                1
                - int(memory.get("MemAvailable", 0))
                / max(1, int(memory.get("MemTotal", 1)))
            )
        )
        battery = battery_status()
        if notify and battery.get("critical") and not self.last_notice:
            (
                subprocess.Popen(
                    [
                        "notify-send",
                        "-u",
                        "critical",
                        "バッテリー残量が少なくなっています",
                        str(battery["percent"]) + "% · 電源を接続してください",
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                if shutil.which("notify-send")
                else None
            )
        self.last_notice = battery.get("critical", False)
        network = command(
            ["nmcli", "-t", "-f", "TYPE,STATE,CONNECTION", "device", "status"]
        )
        connected = [
            line.split(":", 2)
            for line in network.splitlines()
            if ":connected:" in line and not line.startswith("loopback:")
        ]
        connection = next(
            (c for c in connected if c[0] in ("wifi", "ethernet")),
            connected[0] if connected else None,
        )
        backlight = next(iter(pathlib.Path("/sys/class/backlight").glob("*")), None)
        brightness = None
        if backlight and number(backlight / "max_brightness"):
            brightness = round(
                100
                * (number(backlight / "brightness") or 0)
                / number(backlight / "max_brightness")
            )
        temperatures = [
            number(p)
            for p in pathlib.Path("/sys/class/thermal").glob("thermal_zone*/temp")
        ]
        temperatures = [
            v / 1000 for v in temperatures if v is not None and 0 < v < 150000
        ]
        disk = shutil.disk_usage(HOME)
        caps = any(
            read(p) == "1"
            for p in pathlib.Path("/sys/class/leds").glob("*capslock/brightness")
        )
        palette = dict(
            re.findall(
                r"@define-color\s+(\w+)\s+(#[0-9a-fA-F]{6})",
                read(CONFIG / "hypr/waybar/wallust/colors-waybar.css"),
            )
        )
        return {
            "battery": battery,
            "cpu": cpu,
            "memory": ram,
            "temperature": round(max(temperatures)) if temperatures else None,
            "disk": round(100 * disk.used / disk.total),
            "brightness": brightness,
            "caps": caps,
            "network": {
                "connected": bool(connection),
                "wireless": bool(connection and connection[0] == "wifi"),
                "name": connection[2].replace("\\:", ":") if connection else "未接続",
            },
            "nightlight": read(HOME / ".cache/.hyprsunset_state") == "on",
            "idleInhibited": not bool(command(["pgrep", "-x", "hypridle"])),
            "notifications": command(["swaync-client", "-c"], "0"),
            "dnd": command(["swaync-client", "-D"], "false") == "true",
            "profile": command(["powerprofilesctl", "get"], ""),
            "palette": palette,
        }
