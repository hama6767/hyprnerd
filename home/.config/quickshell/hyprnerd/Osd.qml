import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland
PanelWindow {
    id: osd
    property string icon: ""
    property int level: 0
    property string label: ""
    property bool ready: false
    anchors { bottom: true }
    margins.bottom: 110
    implicitWidth: 260; implicitHeight: 65
    color: "transparent"
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "hyprnerd-osd"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
    mask: Region {}
    visible: hide.running
    Timer { id: startup; interval: 1800; running: true; onTriggered: osd.ready = true }
    Timer { id: hide; interval: 1300 }
    Connections {
        target: ShellState
        function onOsd(icon, level, label) {
            if (!osd.ready) return;
            const focused = ShellState.desktop.monitors.find(m => m.focused);
            osd.screen = Quickshell.screens.find(s => focused && s.name === focused.name) || Quickshell.screens[0];
            osd.icon = icon; osd.level = level; osd.label = label; hide.restart();
        }
    }
    Rectangle {
        anchors.fill: parent; radius: 16; color: ShellState.background; border.color: ShellState.edge
        RowLayout {
            anchors.fill: parent; anchors.margins: 16; spacing: 12
            Text { text: osd.icon; color: ShellState.accent; font.family: ShellState.font; font.pixelSize: 25 }
            ColumnLayout {
                Layout.fillWidth: true
                RowLayout { Text { text: osd.label; color: ShellState.foreground; Layout.fillWidth: true } Text { text: osd.level + "%"; color: ShellState.muted } }
                Rectangle { Layout.fillWidth: true; height: 4; radius: 2; color: ShellState.edge; Rectangle { height: parent.height; width: parent.width * Math.min(100, osd.level) / 100; color: ShellState.accent; radius: 2; Behavior on width { NumberAnimation { duration: 100 } } } }
            }
        }
    }
}
