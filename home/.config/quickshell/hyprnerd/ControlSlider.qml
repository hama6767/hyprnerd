import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RowLayout {
    id: control
    property string label: ""
    property real value: 0
    signal changed(real amount)
    spacing: 12
    Text { text: control.label; color: ShellState.foreground; font.family: ShellState.font; font.pixelSize: 13; Layout.preferredWidth: 65 }
    Slider {
        id: slider; Layout.fillWidth: true; from: 0; to: 100; value: control.value
        onMoved: control.changed(value)
        background: Rectangle {
            x: slider.leftPadding; y: slider.topPadding + slider.availableHeight / 2 - height / 2
            width: slider.availableWidth; height: 5; radius: 3; color: ShellState.edge
            Rectangle { width: slider.visualPosition * parent.width; height: parent.height; radius: 3; color: ShellState.accent }
        }
        handle: Rectangle {
            x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
            y: slider.topPadding + slider.availableHeight / 2 - height / 2
            implicitWidth: 15; implicitHeight: 15; radius: 8; color: ShellState.foreground
        }
    }
    Text { text: Math.round(slider.value) + "%"; color: ShellState.muted; font.family: ShellState.font; font.pixelSize: 12; Layout.preferredWidth: 42 }
}
