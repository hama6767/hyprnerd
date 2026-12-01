pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Services.Pipewire
import Quickshell.Services.Mpris

Scope {
    id: state
    readonly property bool testMode: Quickshell.env("HYPRNERD_SHELL_TEST") === "1"
    readonly property string home: Quickshell.env("HOME")
    readonly property string configHome: Quickshell.env("XDG_CONFIG_HOME") || home + "/.config"
    readonly property string helper: Quickshell.env("HYPRNERD_SHELL_HELPER") || configHome + "/hypr/scripts/ShellState.py"
    property var desktop: ({ connected: false, monitors: [], groups: [], current: 1, mode: "tiling" })
    property var system: ({ battery: {present: false}, network: {connected: false, name: "…"}, palette: {}, cpu: 0, memory: 0, disk: 0, notifications: "0" })
    property bool online: false
    property bool barsVisible: true
    property int failures: 0
    readonly property color background: system.palette.background || "#191919"
    readonly property color foreground: system.palette.foreground || "#FCF6F3"
    readonly property color accent: system.palette.color12 || "#72C8C8"
    readonly property color muted: "#8aaba9"
    readonly property color edge: system.palette.color10 || "#18615F"
    readonly property color surface: Qt.lighter(background, 1.22)
    readonly property color danger: "#D58A95"
    readonly property string font: "JetBrainsMono Nerd Font"
    readonly property var sink: Pipewire.defaultAudioSink
    readonly property var source: Pipewire.defaultAudioSource
    readonly property var audio: sink && sink.audio ? sink.audio : null
    readonly property var microphone: source && source.audio ? source.audio : null
    readonly property int volume: audio ? Math.round(audio.volume * 100) : 0
    readonly property var player: {
        const players = Mpris.players.values;
        return players.find(p => p.playbackState === MprisPlaybackState.Playing) || players[0] || null;
    }
    PwObjectTracker { objects: [state.sink, state.source].filter(x => x !== null) }
    property var settings: ({bar: {height: 38, compact: false, title: true, weather: true, network: true, audio: true, tray: true, clock: true, battery: true}, outputs: {}, dock: {enabled: true, size: 38, pins: ["kitty.desktop", "firefox.desktop", "org.kde.dolphin.desktop"]}, weather: {city: "Tallinn", unit: "celsius"}, power: {automatic: true, ac: "balanced", battery: "power-saver"}})
    property var weather: ({city: "", days: []})
    property var pairing: ({})
    property var profiles: []
    property var catalog: []
    property bool presentation: false
    property string message: ""
    property bool messageError: false
    property int requestId: 0
    property var callbacks: ({})
    signal osd(string icon, int level, string label)
    signal result(var response)
    function action(name, argument, callback) {
        if (testMode) return;
        if (!online) { message = "再接続中"; return; }
        const id = ++requestId;
        if (callback) callbacks[id] = callback;
        backend.write(JSON.stringify({id: id, action: name, value: argument === undefined ? "" : argument}) + "\n");
    }
    function setting(key, value) { action("setting", {key: key, value: value}); }
    function outputOption(name, option) { return !settings.outputs[name] || settings.outputs[name][option] !== false; }
    function app(id) { return catalog.find(a => a.id === id); }
    function pin(id) { action("pin", id); }
    function changeVolume(amount) {
        if (audio) audio.volume = Math.max(0, Math.min(1, audio.volume + amount));
    }
    function monitor(name) { return desktop.monitors.find(m => m.name === name) || ({label: "", focused: false, showBar: true, title: ""}); }
    function summary(group) {
        return group.apps.map(a => a.icon + (a.count > 1 ? "×" + a.count : "")).join("  ");
    }
    function accept(line) {
        try {
            const event = JSON.parse(line);
            if (event.kind === "desktop") desktop = event.data;
            if (event.kind === "system") {
                if (system.brightness !== undefined && event.data.brightness !== system.brightness && event.data.brightness !== null)
                    osd("󰃠", event.data.brightness, "明るさ");
                system = event.data;
            }
            if (["settings", "weather", "profiles", "catalog", "presentation", "pairing"].includes(event.kind)) state[event.kind] = event.data;
            if (event.kind === "result") {
                const response = event.data;
                if (!response.ok) { message = response.error; messageError = true; }
                else if (response.action === "workset-save") { message = "保存しました"; messageError = false; }
                else if (response.action === "workset-restore") {
                    message = response.value.placed + "個を配置" + (response.value.missing.length ? " · 未起動: " + response.value.missing.join(", ") : "");
                    messageError = response.value.missing.length > 0;
                }
                if (callbacks[response.id]) { callbacks[response.id](response); delete callbacks[response.id]; }
                result(response);
            }
            online = true; failures = 0;
        } catch (error) { console.warn("Invalid shell state:", error); }
    }
    Process {
        id: backend
        command: ["python3", "-B", state.helper]
        stdinEnabled: true
        running: !state.testMode
        stdout: SplitParser { onRead: data => state.accept(data) }
        onExited: { state.online = false; state.failures++; retry.restart(); }
    }
    Timer { id: retry; interval: Math.min(30000, 1000 * Math.pow(2, Math.min(state.failures, 5))); onTriggered: backend.running = !state.testMode }
    Connections {
        target: state.microphone
        function onVolumeChanged() { state.osd("󰍬", Math.round(state.microphone.volume * 100), "マイク"); }
        function onMutedChanged() { state.osd(state.microphone.muted ? "󰍭" : "󰍬", Math.round(state.microphone.volume * 100), state.microphone.muted ? "マイク消音" : "マイク"); }
    }
    Connections {
        target: state.audio
        function onVolumeChanged() { state.osd(state.audio.muted ? "󰝟" : "󰕾", state.volume, "音量"); }
        function onMutedChanged() { state.osd(state.audio.muted ? "󰝟" : "󰕾", state.volume, state.audio.muted ? "消音" : "音量"); }
    }
}
