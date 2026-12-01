import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    id: root
    property string popupPage: ""
    property string popupScreen: ""
    function showPanel(page) {
        if (["dashboard", "calendar", "apps", "workspaces"].indexOf(page) < 0) return;
        const current = ShellState.desktop.monitors.find(m => m.focused);
        popupScreen = current ? current.name : (Quickshell.screens[0] ? Quickshell.screens[0].name : "");
        popupPage = page;
    }
    Variants {
        model: Quickshell.screens
        Bar { shell: root }
    }
    IpcHandler {
        target: "shell"
        function ping(): string { return "hyprnerd-ready"; }
        function status(): string { return JSON.stringify({online: ShellState.online, screens: Quickshell.screens.map(s => s.name), battery: ShellState.system.battery, current: ShellState.desktop.current, groups: ShellState.desktop.groups.length, popup: root.popupPage}); }
        function panel(page: string): void { root.showPanel(page); }
        function close(): void { root.popupPage = ""; }
        function toggle(): void { ShellState.barsVisible = !ShellState.barsVisible; }
    }
    Component.onCompleted: {
        if (ShellState.testMode) {
            ShellState.desktop = {connected: true, current: 1, mode: "tiling", monitors: [], groups: [{id: 1, apps: [{icon: "", count: 1, name: "Terminal"}], windows: []}]};
            ShellState.system = {battery: {present: true, percent: 66, charging: true, status: "充電中", minutes: 45, devices: [{name: "CMB1"}]}, network: {connected: true, wireless: true, name: "Test network"}, brightness: 60, cpu: 12, memory: 34, disk: 25, temperature: 42, profile: "balanced", notifications: "3", palette: {}};
            console.log("HYPRNERD_SHELL_READY");
        }
    }
}
