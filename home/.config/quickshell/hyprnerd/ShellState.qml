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
    function action(name, argument) {
        if (testMode) return;
        const args = ["python3", "-B", helper, "--action", name];
        if (argument !== undefined) args.push(String(argument));
        Quickshell.execDetached(args);
        refresh.restart();
    }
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
            if (event.kind === "system") system = event.data;
            online = true; failures = 0;
        } catch (error) { console.warn("Invalid shell state:", error); }
    }
    Process {
        id: backend
        command: ["python3", "-B", state.helper]
        running: !state.testMode
        stdout: SplitParser { onRead: data => state.accept(data) }
        onExited: { state.online = false; state.failures++; retry.restart(); }
    }
    Timer { id: retry; interval: Math.min(30000, 1000 * Math.pow(2, Math.min(state.failures, 5))); onTriggered: backend.running = !state.testMode }
    // A one-shot refresh after a click avoids waiting for the low-rate sampler.
    Timer { id: refresh; interval: 450; onTriggered: snapshot.running = true }
    Process {
        id: snapshot
        command: ["python3", "-B", state.helper, "--once"]
        stdout: StdioCollector {
            onStreamFinished: {
                try { const data = JSON.parse(text); state.desktop = data.desktop; state.system = data.system; }
                catch (error) { console.warn("Shell refresh:", error); }
            }
        }
    }
}
