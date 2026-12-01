"""A single JSON-lines backend: coalesced compositor events and bounded worker queues."""

import argparse, concurrent.futures, json, os, select, socket, subprocess, sys, time
from .common import RUNTIME
from .desktop import desktop_status
from .hardware import battery_status
from .system import SystemSampler
from . import (
    actions,
    apps,
    settings,
    weather,
    profiles,
    presentation,
    power,
    bluetooth_agent,
)


def dispatch(name, value):
    if name == "bt-agent":
        return bluetooth_agent.start()
    if name == "bt-answer":
        return bluetooth_agent.answer(value)
    if name == "setting":
        return settings.change(value["key"], value["value"])
    if name == "launch":
        return apps.launch(value)
    if name == "pin":
        data = settings.load()["dock"]["pins"]
        data.remove(value) if value in data else data.append(value)
        return settings.change("dock.pins", data)
    if name == "workset-save":
        return profiles.capture(value)
    if name == "workset-edit":
        return profiles.save(value)
    if name == "workset-delete":
        return profiles.remove(value)
    if name == "workset-restore":
        return profiles.restore(value)
    if name == "place":
        return profiles.place(value)
    if name == "locate":
        return weather.locate(value)
    if name == "weather-refresh":
        return weather.current(settings.load()["weather"], True)
    if name == "presentation":
        return presentation.toggle()
    if name == "charge-limit":
        return power.limit(value)
    return actions.action(name, value)


def stream():
    sampler = SystemSampler()
    last = {}
    pending = b""
    stdin_pending = b""
    desktop_due = 0
    next_system = 0
    next_weather = 0
    tasks = []
    pool = concurrent.futures.ThreadPoolExecutor(
        max_workers=2, thread_name_prefix="hyprnerd-io"
    )
    action_pool = concurrent.futures.ThreadPoolExecutor(
        max_workers=1, thread_name_prefix="hyprnerd-action"
    )
    signature = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", "")
    connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    connection.connect(str(RUNTIME / "hypr" / signature / ".socket2.sock"))
    connection.setblocking(False)

    def emit(kind, data):
        encoded = json.dumps({"kind": kind, "data": data}, ensure_ascii=False)
        if kind == "result" or last.get(kind) != encoded:
            print(encoded, flush=True)
            last[kind] = encoded

    def config():
        data = settings.load()
        emit("settings", data)
        emit("presentation", presentation.active())
        emit("profiles", profiles.listing())
        return data

    def sample():
        data = sampler.sample()
        power.automatic(settings.load()["power"], data["battery"])
        data["chargeHelper"] = power.HELPER.exists()
        return data

    configuration = config()
    emit(
        "catalog",
        [
            {k: v[k] for k in ("id", "name", "icon", "class")}
            for v in apps.catalog().values()
        ],
    )
    inputs = [connection, sys.stdin.fileno()]
    try:
        while True:
            now = time.monotonic()
            while not bluetooth_agent.EVENTS.empty():
                emit("pairing", bluetooth_agent.EVENTS.get_nowait())
            for task in tasks[:]:
                future, kind, request = task
                if not future.done():
                    continue
                tasks.remove(task)
                try:
                    result = future.result()
                    if request is not None:
                        emit(
                            "result",
                            {
                                "id": request["id"],
                                "action": request["action"],
                                "ok": True,
                                "value": result,
                            },
                        )
                        configuration = config()
                        desktop_due = 0
                        next_system = 0
                        if (
                            request["action"].startswith("setting")
                            or request["action"] == "weather-refresh"
                        ):
                            next_weather = 0
                    else:
                        emit(kind, result)
                except Exception as error:
                    if request is not None:
                        emit(
                            "result",
                            {
                                "id": request["id"],
                                "action": request["action"],
                                "ok": False,
                                "error": str(error),
                            },
                        )
                    else:
                        print(
                            "hyprnerd " + kind + ": " + type(error).__name__,
                            file=sys.stderr,
                        )
            if desktop_due is not None and now >= desktop_due:
                emit("desktop", desktop_status())
                desktop_due = None
            if now >= next_system and not any(k == "system" for _, k, _ in tasks):
                tasks.append((pool.submit(sample), "system", None))
                next_system = now + 5
                configuration = config()
                if desktop_due is None:
                    desktop_due = next_system
            if now >= next_weather and not any(k == "weather" for _, k, _ in tasks):
                tasks.append(
                    (
                        pool.submit(weather.current, configuration["weather"]),
                        "weather",
                        None,
                    )
                )
                next_weather = now + 1200
            ready, _, _ = select.select(inputs, [], [], 0.08)
            for source in ready:
                if source == connection:
                    chunk = connection.recv(65536)
                    if not chunk:
                        return
                    pending += chunk
                    if len(pending) > 1048576:
                        pending = b""
                    while b"\n" in pending:
                        line, pending = pending.split(b"\n", 1)
                        event = line.partition(b">>")[0]
                        if event in (
                            b"focusedmon",
                            b"activewindowv2",
                            b"windowtitlev2",
                            b"openwindow",
                            b"closewindow",
                            b"movewindow",
                            b"workspace",
                            b"monitoradded",
                            b"monitorremoved",
                            b"configreloaded",
                        ):
                            desktop_due = min(
                                desktop_due or float("inf"), time.monotonic() + 0.08
                            )
                else:
                    chunk = os.read(source, 65536)
                    if not chunk:
                        inputs.remove(source)
                        continue
                    stdin_pending += chunk
                    if len(stdin_pending) > 1048576:
                        stdin_pending = b""
                        continue
                    while b"\n" in stdin_pending:
                        line, stdin_pending = stdin_pending.split(b"\n", 1)
                        try:
                            request = json.loads(line)
                            if (
                                not isinstance(request, dict)
                                or not isinstance(request.get("id"), int)
                                or not isinstance(request.get("action"), str)
                            ):
                                raise ValueError("要求形式が不正です")
                            if sum(r is not None for _, _, r in tasks) >= 32:
                                raise ValueError("処理待ちが多すぎます")
                            tasks.append(
                                (
                                    action_pool.submit(
                                        dispatch,
                                        request["action"],
                                        request.get("value", ""),
                                    ),
                                    "action",
                                    request,
                                )
                            )
                        except (ValueError, TypeError) as error:
                            emit("result", {"id": 0, "ok": False, "error": str(error)})
    finally:
        connection.close()
        pool.shutdown(wait=False, cancel_futures=True)
        action_pool.shutdown(wait=False, cancel_futures=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--battery", action="store_true")
    parser.add_argument("--action", nargs="+")
    args = parser.parse_args()
    try:
        if args.action:
            name = args.action[0]
            value = args.action[1] if len(args.action) > 1 else ""
            if value.startswith(("{", "[")):
                value = json.loads(value)
            result = dispatch(name, value)
            print(json.dumps(result, ensure_ascii=False))
        elif args.battery:
            print(json.dumps(battery_status(), ensure_ascii=False))
        elif args.once:
            print(
                json.dumps(
                    {
                        "desktop": desktop_status(),
                        "system": SystemSampler().sample(notify=False),
                    },
                    ensure_ascii=False,
                )
            )
        else:
            stream()
    except BrokenPipeError:
        pass
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print("Hyprnerd: " + str(error), file=sys.stderr)
        sys.exit(1)
