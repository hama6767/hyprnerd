import QtQuick
import QtQuick.Layouts
ColumnLayout {
    id: pane
    property int selectedIndex: 0
    property var matches: ShellState.catalog.filter(a => a.name.toLowerCase().includes(search.text.toLowerCase())).slice(0, 12)
    function launch(id) { ShellState.action("launch", id); shell.popupPage = ""; }
    Component.onCompleted: Qt.callLater(() => search.forceActiveFocus())
    required property var shell
    spacing: 12
    Text { text: "アプリ"; color: ShellState.foreground; font.pixelSize: 20 }
    Flow {
        Layout.fillWidth: true; spacing: 6
        Repeater {
            model: [{text: " Terminal", action: "terminal"}, {text: " Files", action: "files"}, {text: " Browser", action: "browser"}, {text: "󰸉 壁紙", action: "wallpaper"}, {text: "󰔎 配色", action: "theme"}, {text: "󰈈 黒い壁紙", action: "privacy"}, {text: "󰌌 キー配列", action: "keyboard"}, {text: "󰋖 ヘルプ", action: "help"}]
            Pill { required property var modelData; text: modelData.text; quiet: false; onClicked: ShellState.action(modelData.action) }
        }
    }
    Flow {
        Layout.fillWidth: true; spacing: 6
        Repeater {
            model: [{page: "profiles", name: "󰏗 作業セット"}, {page: "workspaces", name: "󰍉 ワークスペース"}, {page: "weather", name: "󰖙 天気"}, {page: "connections", name: "󰖩 接続"}, {page: "settings", name: "󰒓 設定"}]
            Pill { required property var modelData; text: modelData.name; onClicked: shell.showPanel(modelData.page) }
        }
    }
    Field {
        id: search; placeholderText: "アプリを検索"; Layout.fillWidth: true
        onTextChanged: pane.selectedIndex = 0
        onAccepted: { if (pane.matches.length) pane.launch(pane.matches[pane.selectedIndex].id); }
        Keys.onDownPressed: pane.selectedIndex = Math.min(pane.matches.length - 1, pane.selectedIndex + 1)
        Keys.onUpPressed: pane.selectedIndex = Math.max(0, pane.selectedIndex - 1)
    }
    Repeater {
        model: pane.matches
        RowLayout {
            required property var modelData
            required property int index
            Layout.fillWidth: true
            Pill { text: modelData.name; selected: index === pane.selectedIndex; Layout.fillWidth: true; onClicked: pane.launch(modelData.id) }
            Pill { text: "󰐃"; selected: ShellState.settings.dock.pins.includes(modelData.id); onClicked: ShellState.pin(modelData.id) }
        }
    }
}
