"""Open-Meteo, one cached request per 20 minutes, with a stale-data fallback."""

import json, time, urllib.parse, urllib.request
from .common import STATE
from .settings import atomic

PATH = STATE / "weather.json"


def request(url):
    with urllib.request.urlopen(
        urllib.request.Request(url, headers={"User-Agent": "hyprnerd/1"}), timeout=10
    ) as response:
        return json.load(response)


def locate(city):
    values = request(
        "https://geocoding-api.open-meteo.com/v1/search?"
        + urllib.parse.urlencode(
            {"name": city, "count": 5, "language": "ja", "format": "json"}
        )
    ).get("results", [])
    return [
        {
            "city": v["name"] + ", " + v.get("country", ""),
            "latitude": v["latitude"],
            "longitude": v["longitude"],
        }
        for v in values
    ]


def description(code):
    if code == 0:
        return "晴れ", "󰖙"
    if code in (1, 2):
        return "晴れ時々曇り", "󰖕"
    if code == 3:
        return "曇り", "󰖐"
    if code in (45, 48):
        return "霧", "󰖑"
    if 71 <= code <= 77 or code in (85, 86):
        return "雪", "󰖘"
    if code >= 95:
        return "雷雨", "󰖓"
    return "雨", "󰖗"


def current(settings, force=False):
    key = [settings["latitude"], settings["longitude"], settings["unit"]]
    try:
        old = json.loads(PATH.read_text())
    except (OSError, ValueError):
        old = {}
    if (
        not force
        and old.get("key") == key
        and time.time() - old.get("updated", 0) < 1200
    ):
        return old
    try:
        params = {
            "latitude": key[0],
            "longitude": key[1],
            "temperature_unit": key[2],
            "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "forecast_days": 5,
            "timezone": "auto",
        }
        data = request(
            "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(params)
        )
        c = data["current"]
        d = data["daily"]
        label, icon = description(c["weather_code"])
        result = {
            "key": key,
            "city": settings["city"],
            "updated": time.time(),
            "temperature": round(c["temperature_2m"]),
            "feels": round(c["apparent_temperature"]),
            "wind": c["wind_speed_10m"],
            "label": label,
            "icon": icon,
            "unit": "°F" if key[2] == "fahrenheit" else "°C",
            "days": [
                {
                    "date": day,
                    "high": round(d["temperature_2m_max"][i]),
                    "low": round(d["temperature_2m_min"][i]),
                    "rain": d["precipitation_probability_max"][i],
                    "icon": description(d["weather_code"][i])[1],
                }
                for i, day in enumerate(d["time"])
            ],
            "stale": False,
        }
        atomic(PATH, result)
        return result
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return (
            {**old, "stale": True}
            if old.get("key") == key
            else {"stale": True, "city": settings["city"]}
        )
