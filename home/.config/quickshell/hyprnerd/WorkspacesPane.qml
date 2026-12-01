import QtQuick
import QtQuick.Layouts
ColumnLayout {
    id: pane
    spacing: 12
    RowLayout {
        Text { text: "ワークスペース"; color: ShellState.foreground; font.pixelSize: 20; Layout.fillWidth: true }
        Pill { text: "＋"; onClicked: ShellState.action("new") }
    }
    Field { id: search; placeholderText: "ウィンドウを検索"; Layout.fillWidth: true }
    Repeater {
        model: ShellState.desktop.groups
        ColumnLayout {
            id: group
            required property var modelData
            Layout.fillWidth: true
            Pill { text: modelData.id + "   " + ShellState.summary(modelData); selected: modelData.id === ShellState.desktop.current; onClicked: mouse => ShellState.action(mouse.button === Qt.RightButton ? "move" : "desktop", modelData.id) }
            Repeater {
                model: ShellState.desktop.monitors
                Rectangle {
                    id: output
                    required property var modelData
                    Layout.fillWidth: true
                    implicitHeight: Math.max(62, content.implicitHeight + 20)
                    radius: 10; color: drop.containsDrag ? Qt.rgba(ShellState.accent.r, ShellState.accent.g, ShellState.accent.b, .12) : "transparent"; border.color: drop.containsDrag ? ShellState.accent : ShellState.edge
                    ColumnLayout {
                        id: content; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 10 }
                        Text { text: output.modelData.label; color: output.modelData.focused ? ShellState.accent : ShellState.muted; font.family: ShellState.font; font.bold: true }
                        Flow {
                            Layout.fillWidth: true; spacing: 8
                            Repeater { model: group.modelData.windows.filter(w => w.output === output.modelData.name && (w.app + (ShellState.presentation ? "" : w.title)).toLowerCase().includes(search.text.toLowerCase())); WindowCard { required property var modelData; windowData: modelData } }
                        }
                    }
                    DropArea {
                        id: drop; anchors.fill: parent; keys: ["hyprnerd-window"]
                        onDropped: event => { if (event.source && event.source.address) { ShellState.action("place", {address: event.source.address, group: group.modelData.id, output: output.modelData.name}); event.acceptProposedAction(); } }
                    }
                }
            }
        }
    }
}
