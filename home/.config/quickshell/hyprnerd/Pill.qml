import QtQuick
import QtQuick.Controls

Rectangle {
    id: pill
    property string text: ""
    property string hint: ""
    property bool selected: false
    property bool quiet: true
    property color textColor: selected ? ShellState.background : ShellState.foreground
    property int textSize: 12
    signal clicked(var mouse)
    signal scrolled(real delta)
    implicitWidth: label.implicitWidth + 18
    implicitHeight: 28
    radius: 8
    color: selected ? ShellState.accent : mouse.containsMouse ? Qt.rgba(ShellState.accent.r, ShellState.accent.g, ShellState.accent.b, .15) : quiet ? "transparent" : ShellState.surface
    border.color: selected ? ShellState.accent : mouse.containsMouse ? ShellState.edge : "transparent"
    border.width: 1
    Behavior on color { ColorAnimation { duration: 130 } }
    Text {
        id: label; anchors.centerIn: parent
        text: pill.text; textFormat: Text.PlainText
        color: pill.textColor; font.family: ShellState.font; font.pixelSize: pill.textSize
        font.bold: pill.selected
    }
    MouseArea {
        id: mouse; anchors.fill: parent; hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
        cursorShape: Qt.PointingHandCursor
        onClicked: event => pill.clicked(event)
        onWheel: event => pill.scrolled(event.angleDelta.y)
    }
    HoverHint { target: pill; text: pill.hint; hovered: mouse.containsMouse && !mouse.pressed && pill.visible }
}
