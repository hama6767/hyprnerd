import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
ColumnLayout {
    id: pane
    property var places: []
    spacing: 14
    RowLayout {
        Text { text: ShellState.weather.city || "天気"; color: ShellState.foreground; font.pixelSize: 19; Layout.fillWidth: true; elide: Text.ElideRight }
        Pill { text: "󰑐"; onClicked: ShellState.action("weather-refresh") }
    }
    Text { text: (ShellState.weather.icon || "󰖐") + "  " + (ShellState.weather.temperature === undefined ? "--" : ShellState.weather.temperature) + (ShellState.weather.unit || "°C"); color: ShellState.accent; font.family: ShellState.font; font.pixelSize: 40 }
    Text { text: (ShellState.weather.label || "取得中") + (ShellState.weather.feels === undefined ? "" : " · 体感 " + ShellState.weather.feels + "°  ·  風 " + ShellState.weather.wind + " km/h"); color: ShellState.foreground }
    Text { visible: ShellState.weather.stale || false; text: "オフライン · 最後に取得した天気"; color: ShellState.muted; font.pixelSize: 11 }
    Repeater {
        model: ShellState.weather.days || []
        RowLayout {
            required property var modelData
            Layout.fillWidth: true
            Text { text: modelData.date.slice(5); color: ShellState.foreground; Layout.fillWidth: true }
            Text { text: modelData.icon; font.family: ShellState.font; color: ShellState.accent; font.pixelSize: 19 }
            Text { text: modelData.low + "° / " + modelData.high + "°"; color: ShellState.foreground; Layout.preferredWidth: 100; horizontalAlignment: Text.AlignRight }
            Text { text: (modelData.rain || 0) + "%"; color: ShellState.muted; Layout.preferredWidth: 45; horizontalAlignment: Text.AlignRight }
        }
    }
    Rectangle { Layout.fillWidth: true; height: 1; color: ShellState.edge }
    RowLayout {
        Field { id: city; placeholderText: "都市名"; Layout.fillWidth: true; onAccepted: search.clicked(null) }
        Pill { id: search; text: "検索"; onClicked: ShellState.action("locate", city.text, r => { if (r.ok) pane.places = r.value; }) }
    }
    Repeater {
        model: pane.places
        Pill {
            required property var modelData
            text: modelData.city
            onClicked: { ShellState.setting("weather.city", modelData.city); ShellState.setting("weather.latitude", modelData.latitude); ShellState.setting("weather.longitude", modelData.longitude); pane.places = []; }
        }
    }
    RowLayout {
        Pill { text: "°C"; selected: ShellState.settings.weather.unit === "celsius"; onClicked: ShellState.setting("weather.unit", "celsius") }
        Pill { text: "°F"; selected: ShellState.settings.weather.unit === "fahrenheit"; onClicked: ShellState.setting("weather.unit", "fahrenheit") }
        Item { Layout.fillWidth: true }
        Text { text: "Open-Meteo"; color: ShellState.muted; font.pixelSize: 11; MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: Qt.openUrlExternally("https://open-meteo.com/") } }
    }
}
