import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    id: root
    property var dockVisibility: ({})
    property string popupPage: ""
    property string popupScreen: ""
    function showPanel(page) {
        if (["dashboard", "calendar", "apps", "workspaces", "connections", "weather", "settings", "profiles"].indexOf(page) < 0) return;
        const current = ShellState.desktop.monitors.find(m => m.focused);
        popupScreen = current ? current.name : (Quickshell.screens[0] ? Quickshell.screens[0].name : "");
        popupPage = page;
    }
    Variants {
        model: Quickshell.screens
        Bar { shell: root }
    }
    Variants {
        model: Quickshell.screens
        Dock { shell: root }
    }
    Osd {
    }
    IpcHandler {
        target: "shell"
        function ping(): string { return "hyprnerd-ready"; }
        function status(): string { return JSON.stringify({online: ShellState.online, screens: Quickshell.screens.map(s => s.name), battery: ShellState.system.battery, current: ShellState.desktop.current, groups: ShellState.desktop.groups.length, popup: root.popupPage, docks: root.dockVisibility}); }
        function panel(page: string): void { root.showPanel(page); }
        function dock(): void { ShellState.setting("dock.enabled", !ShellState.settings.dock.enabled); }
        function presentation(): void { ShellState.action("presentation"); }
        function osd(icon: string, level: int, label: string): void { ShellState.osd(icon, level, label); }
        function close(): void { root.popupPage = ""; }
        function toggle(): void { ShellState.barsVisible = !ShellState.barsVisible; }
    }
    Connections { target: ShellState; function onPairingChanged() { if (ShellState.pairing.id) root.showPanel("connections"); } }
    Component.onCompleted: {
        if (ShellState.testMode) {
            ShellState.desktop = {connected: true, current: 1, mode: "tiling", monitors: [{name: "HEADLESS-1", label: "A", focused: true, showBar: true, title: "Test"}], groups: [{id: 1, apps: [{icon: "", count: 1, name: "Terminal"}], windows: [{address: "0x123", app: "kitty", title: "Terminal", output: "HEADLESS-1"}]}]};
            ShellState.system = {battery: {present: true, percent: 66, charging: true, status: "充電中", minutes: 45, devices: [{name: "CMB1"}]}, network: {connected: true, wireless: true, name: "Test network"}, brightness: 60, cpu: 12, memory: 34, disk: 25, temperature: 42, profile: "balanced", notifications: "3", palette: {}};
            ShellState.catalog = [{id: "kitty.desktop", name: "Terminal", icon: "utilities-terminal", class: "kitty"}];
            ShellState.profiles = [{version: 1, id: "00000000000000000000000000000000", name: "開発", windows: [{app: "kitty.desktop", class: "kitty", output: "HEADLESS-1", group: 1, floating: false, identity: ["", "", ""], rect: [0,0,1,1]}]}];
            console.log("HYPRNERD_SHELL_READY");
        }
    }
}
