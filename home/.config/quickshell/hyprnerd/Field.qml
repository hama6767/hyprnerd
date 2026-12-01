import QtQuick
import QtQuick.Controls
TextField {
    id: field
    color: ShellState.foreground
    placeholderTextColor: ShellState.muted
    selectByMouse: true
    font.family: ShellState.font
    font.pixelSize: 13
    padding: 10
    background: Rectangle { radius: 8; color: ShellState.surface; border.width: 1; border.color: field.activeFocus ? ShellState.accent : ShellState.edge }
}
