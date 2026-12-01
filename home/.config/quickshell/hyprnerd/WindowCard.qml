import QtQuick
import Quickshell
import Quickshell.Wayland
Item {
    id: card
    required property var windowData
    property var handle: ToplevelManager.toplevels.values.find(t => t.appId.toLowerCase() === windowData.app.toLowerCase() && t.title === windowData.title) || null
    width: 145; height: 112
    Rectangle {
        id: preview
        property string address: card.windowData.address
        width: card.width; height: card.height
        radius: 8; color: ShellState.surface; border.color: pointer.containsMouse ? ShellState.accent : ShellState.edge
        Drag.active: pointer.drag.active
        Drag.source: preview
        Drag.hotSpot.x: width / 2
        Drag.hotSpot.y: height / 2
        Drag.keys: ["hyprnerd-window"]
        z: pointer.drag.active ? 100 : 0
        ScreencopyView {
            anchors { top: parent.top; left: parent.left; right: parent.right; margins: 4 }
            height: 77
            captureSource: card.visible && !ShellState.presentation ? card.handle : null
            live: card.visible && !ShellState.presentation
            paintCursor: false
        }
        Text { anchors.centerIn: parent; visible: !card.handle || ShellState.presentation; text: card.windowData.app; textFormat: Text.PlainText; color: ShellState.muted; width: parent.width - 12; elide: Text.ElideRight; horizontalAlignment: Text.AlignHCenter }
        Text { anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 7 } text: ShellState.presentation ? card.windowData.app : card.windowData.title; textFormat: Text.PlainText; elide: Text.ElideRight; color: ShellState.foreground; font.pixelSize: 10 }
        MouseArea {
            id: pointer; anchors.fill: parent; hoverEnabled: true; drag.target: preview; drag.threshold: 8; cursorShape: Qt.PointingHandCursor
            onReleased: { preview.Drag.drop(); preview.x = 0; preview.y = 0; }
            onCanceled: { preview.x = 0; preview.y = 0; }
            onClicked: ShellState.action("focus", card.windowData.address)
        }
    }
}
