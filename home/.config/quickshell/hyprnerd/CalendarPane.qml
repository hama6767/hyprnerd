import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: calendar
    property date month: new Date(new Date().getFullYear(), new Date().getMonth(), 1)
    spacing: 12
    RowLayout {
        Pill { text: "‹"; onClicked: calendar.month = new Date(calendar.month.getFullYear(), calendar.month.getMonth() - 1, 1) }
        Text { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: Qt.formatDate(calendar.month, "yyyy年 M月"); color: ShellState.foreground; font.pixelSize: 16; font.family: ShellState.font }
        Pill { text: "›"; onClicked: calendar.month = new Date(calendar.month.getFullYear(), calendar.month.getMonth() + 1, 1) }
    }
    GridLayout {
        columns: 7; rowSpacing: 4; columnSpacing: 7
        Repeater {
            model: ["月", "火", "水", "木", "金", "土", "日"]
            Text { required property string modelData; text: modelData; color: ShellState.muted; font.pixelSize: 12; horizontalAlignment: Text.AlignHCenter; Layout.preferredWidth: 36 }
        }
        Repeater {
            model: 42
            Rectangle {
                required property int index
                property date day: new Date(calendar.month.getFullYear(), calendar.month.getMonth(), 1 - ((calendar.month.getDay() + 6) % 7) + index)
                property bool today: day.toDateString() === new Date().toDateString()
                Layout.preferredWidth: 36; Layout.preferredHeight: 32; radius: 8
                color: today ? ShellState.accent : "transparent"
                Text { anchors.centerIn: parent; text: parent.day.getDate(); color: parent.today ? ShellState.background : parent.day.getMonth() === calendar.month.getMonth() ? ShellState.foreground : ShellState.edge; font.pixelSize: 13; font.family: ShellState.font }
            }
        }
    }
    Pill { Layout.alignment: Qt.AlignHCenter; text: "今日に戻る"; onClicked: calendar.month = new Date(new Date().getFullYear(), new Date().getMonth(), 1) }
}
