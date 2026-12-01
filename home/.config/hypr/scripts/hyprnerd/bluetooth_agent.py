"""BlueZ authentication inside the shell, using the existing PyGObject dependency."""

import queue, threading, uuid

EVENTS = queue.Queue()
AGENT = None
XML = """<node><interface name="org.bluez.Agent1">
<method name="Release"/><method name="Cancel"/>
<method name="RequestPinCode"><arg type="o" direction="in"/><arg type="s" direction="out"/></method>
<method name="DisplayPinCode"><arg type="o" direction="in"/><arg type="s" direction="in"/></method>
<method name="RequestPasskey"><arg type="o" direction="in"/><arg type="u" direction="out"/></method>
<method name="DisplayPasskey"><arg type="o" direction="in"/><arg type="u" direction="in"/><arg type="q" direction="in"/></method>
<method name="RequestConfirmation"><arg type="o" direction="in"/><arg type="u" direction="in"/></method>
<method name="RequestAuthorization"><arg type="o" direction="in"/></method>
<method name="AuthorizeService"><arg type="o" direction="in"/><arg type="s" direction="in"/></method>
</interface></node>"""


class Agent:
    def __init__(self):
        self.pending = {}
        self.ready = threading.Event()
        self.error = None
        threading.Thread(target=self.run, daemon=True, name="bluez-agent").start()
        if not self.ready.wait(8):
            raise RuntimeError("Bluetooth認証の起動がタイムアウトしました")
        if self.error:
            raise RuntimeError(self.error)

    def run(self):
        try:
            from gi.repository import Gio, GLib

            self.GLib = GLib
            self.connection = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
            self.connection.register_object(
                "/org/hyprnerd/agent",
                Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0],
                self.call,
                None,
                None,
            )
            for method, args in [
                (
                    "RegisterAgent",
                    GLib.Variant("(os)", ("/org/hyprnerd/agent", "KeyboardDisplay")),
                ),
                ("RequestDefaultAgent", GLib.Variant("(o)", ("/org/hyprnerd/agent",))),
            ]:
                self.connection.call_sync(
                    "org.bluez",
                    "/org/bluez",
                    "org.bluez.AgentManager1",
                    method,
                    args,
                    None,
                    Gio.DBusCallFlags.NONE,
                    5000,
                    None,
                )
            self.ready.set()
            GLib.MainLoop().run()
        except Exception as error:
            self.error = str(error)
            self.ready.set()

    def call(self, connection, sender, path, interface, method, parameters, invocation):
        values = parameters.unpack()
        if method in ("Release", "Cancel"):
            for pending in self.pending.values():
                pending.return_dbus_error("org.bluez.Error.Canceled", "Cancelled")
            self.pending.clear()
            EVENTS.put({})
            invocation.return_value(None)
            return
        identifier = uuid.uuid4().hex
        event = {
            "id": identifier,
            "kind": method,
            "device": values[0].split("/")[-1].removeprefix("dev_").replace("_", ":"),
            "code": str(values[1]) if len(values) > 1 else "",
        }
        if method in ("DisplayPasskey", "RequestConfirmation"):
            event["code"] = str(values[1]).zfill(6)
        if method.startswith("Display"):
            invocation.return_value(None)
        else:
            self.pending[identifier] = invocation

            def expire():
                pending = self.pending.pop(identifier, None)
                if pending:
                    pending.return_dbus_error("org.bluez.Error.Canceled", "Timed out")
                    EVENTS.put({})
                return False

            self.GLib.timeout_add_seconds(60, expire)
        EVENTS.put(event)

    def answer(self, value):
        identifier = value.get("id")
        accept = value.get("accept") is True
        code = str(value.get("code", ""))
        kind = value.get("kind")
        if (
            kind == "RequestPasskey"
            and accept
            and (not code.isdecimal() or not 0 <= int(code) <= 999999)
        ):
            raise ValueError("パスキーは6桁の数字です")
        if kind == "RequestPinCode" and accept and not 1 <= len(code) <= 16:
            raise ValueError("PINは1〜16文字です")

        def finish():
            pending = self.pending.pop(identifier, None)
            if pending:
                if not accept:
                    pending.return_dbus_error("org.bluez.Error.Rejected", "Rejected")
                else:
                    variant = (
                        self.GLib.Variant("(s)", (code,))
                        if kind == "RequestPinCode"
                        else (
                            self.GLib.Variant("(u)", (int(code),))
                            if kind == "RequestPasskey"
                            else None
                        )
                    )
                    pending.return_value(variant)
            EVENTS.put({})
            return False

        self.GLib.idle_add(finish)


def start():
    global AGENT
    if AGENT is None:
        AGENT = Agent()


def answer(value):
    if AGENT:
        AGENT.answer(value)
