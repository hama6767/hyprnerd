import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland
PanelWindow {
    id: dock
    required property var modelData
    required property var shell
    screen: modelData
    property bool revealed: false
    onRevealedChanged: { const states = Object.assign({}, shell.dockVisibility); states[modelData.name] = revealed; shell.dockVisibility = states; }
    Component.onDestruction: { const states = Object.assign({}, shell.dockVisibility); delete states[modelData.name]; shell.dockVisibility = states; }
    property int iconSize: ShellState.settings.dock.size
    property var items: {
        const pins = ShellState.settings.dock.pins;
        let result = pins.map(id => ({id: id, app: ShellState.app(id), windows: []}));
        const windows = ShellState.desktop.groups.reduce((all, g) => all.concat(g.windows), []).filter(w => w.output === dock.modelData.name);
        for (const window of windows) {
            const app = ShellState.catalog.find(a => a.class.toLowerCase() === window.app.toLowerCase() || a.id.replace(/\.desktop$/, "").toLowerCase() === window.app.toLowerCase());
            const id = app ? app.id : window.app;
            let item = result.find(a => a.id === id);
            if (!item) { item = {id: id, app: app || {name: window.app, icon: "application-x-executable"}, windows: []}; result.push(item); }
            item.windows.push(window);
        }
        return result.filter(a => a.app || a.windows.length).slice(0, Math.max(3, Math.floor((dock.modelData.width - 80) / (iconSize + 12))));
    }
    anchors { bottom: true }
    implicitWidth: Math.max(80, items.length * (iconSize + 12) + 32)
    implicitHeight: iconSize + 36
    exclusiveZone: 0
    exclusionMode: ExclusionMode.Ignore
    color: "transparent"
    visible: ShellState.settings.dock.enabled && ShellState.outputOption(modelData.name, "dock")
    WlrLayershell.namespace: "hyprnerd-dock"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
    mask: Region { x: 0; y: dock.revealed ? 0 : dock.height - 5; width: dock.width; height: dock.revealed ? dock.height : 5 }
    Timer { id: hide; interval: 550; onTriggered: dock.revealed = false }
    HoverHandler { onHoveredChanged: { if (hovered) { hide.stop(); dock.revealed = true; } else hide.restart(); } }
    Rectangle {
        id: body
        x: 0; y: dock.revealed ? 4 : dock.height + 2
        width: dock.width; height: dock.height - 10
        radius: 17; color: Qt.rgba(ShellState.background.r, ShellState.background.g, ShellState.background.b, .94); border.color: ShellState.edge
        Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
        Row {
            anchors.centerIn: parent; spacing: 12
            Repeater {
                model: dock.items
                Item {
                    id: entry
                    required property var modelData
                    property int cycle: 0
                    width: dock.iconSize; height: dock.iconSize + 12
                    Image { anchors.horizontalCenter: parent.horizontalCenter; y: 1; width: dock.iconSize; height: dock.iconSize; source: modelData.app ? Quickshell.iconPath(modelData.app.icon, "application-x-executable") : ""; sourceSize.width: 64; sourceSize.height: 64; scale: pointer.containsMouse ? 1.1 : 1; Behavior on scale { NumberAnimation { duration: 100 } } }
                    Rectangle { anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; width: Math.min(20, 4 + modelData.windows.length * 3); height: 3; radius: 2; color: ShellState.accent; visible: modelData.windows.length > 0 }
                    MouseArea {
                        id: pointer; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
                        onClicked: mouse => {
                            if (mouse.button === Qt.RightButton && entry.modelData.id.endsWith(".desktop")) ShellState.pin(entry.modelData.id);
                            else if (mouse.button === Qt.MiddleButton || !entry.modelData.windows.length) ShellState.action("launch", entry.modelData.id);
                            else { ShellState.action("focus", entry.modelData.windows[entry.cycle % entry.modelData.windows.length].address); entry.cycle++; }
                        }
                    }
                }
            }
        }
    }
}
