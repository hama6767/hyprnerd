import QtQuick
import Quickshell

PopupWindow {
    id: hint
    required property Item target
    property string text: ""
    property bool hovered: false
    property bool ready: false
    onHoveredChanged: { ready = false; if (hovered) delay.restart(); else delay.stop(); }
    Timer { id: delay; interval: 900; onTriggered: hint.ready = true }
    visible: hovered && ready && text.length > 0
    grabFocus: false
    // An empty input region makes the explanation completely click-through.
    mask: Region {}
    anchor.window: target.QsWindow.window
    anchor.edges: Edges.Bottom
    anchor.gravity: Edges.Bottom
    anchor.onAnchoring: {
        const point = target.mapToItem(target.QsWindow.window.contentItem, 0, target.height + 10);
        anchor.rect.x = point.x; anchor.rect.y = point.y;
        anchor.rect.width = target.width; anchor.rect.height = 1;
    }
    implicitWidth: Math.min(380, label.implicitWidth + 24)
    implicitHeight: label.implicitHeight + 20
    color: "transparent"
    Rectangle {
        anchors.fill: parent; radius: 8; color: ShellState.background; border.color: ShellState.edge
        Text {
            id: label; anchors.fill: parent; anchors.margins: 10
            text: hint.text; textFormat: Text.PlainText; wrapMode: Text.Wrap
            color: ShellState.foreground; font.pixelSize: 11
        }
    }
}
