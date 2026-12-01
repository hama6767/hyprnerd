import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
ColumnLayout {
    spacing: 12
    Text { text: "設定"; color: ShellState.foreground; font.pixelSize: 20 }
    Text { text: "ワークスペース"; color: ShellState.foreground; font.pixelSize: 16 }
    RowLayout {
        Pill { text: "全モニター連動"; selected: ShellState.desktop.scope !== "monitor"; onClicked: ShellState.action("workspace-scope", "all") }
        Pill { text: "モニターごと"; selected: ShellState.desktop.scope === "monitor"; onClicked: ShellState.action("workspace-scope", "monitor") }
    }
    RowLayout {
        Pill { text: "タイル"; selected: ShellState.desktop.layout !== "scrolling"; onClicked: ShellState.action("layout", "dwindle") }
        Pill { text: "スクロール"; selected: ShellState.desktop.layout === "scrolling"; onClicked: ShellState.action("layout", "scrolling") }
    }
    Rectangle { Layout.fillWidth: true; height: 1; color: ShellState.edge }
    RowLayout {
        Pill { text: "標準"; selected: !ShellState.settings.bar.compact; onClicked: ShellState.setting("bar.compact", false) }
        Pill { text: "コンパクト"; selected: ShellState.settings.bar.compact; onClicked: ShellState.setting("bar.compact", true) }
        Text { text: "バー " + ShellState.settings.bar.height + "px"; color: ShellState.muted }
        Pill { text: "−"; onClicked: ShellState.setting("bar.height", Math.max(30, ShellState.settings.bar.height - 2)) }
        Pill { text: "＋"; onClicked: ShellState.setting("bar.height", Math.min(54, ShellState.settings.bar.height + 2)) }
    }
    Flow {
        Layout.fillWidth: true; spacing: 5
        Repeater {
            model: [{id: "title", name: "ウィンドウ名"}, {id: "weather", name: "天気"}, {id: "network", name: "接続"}, {id: "audio", name: "音量"}, {id: "tray", name: "トレイ"}, {id: "clock", name: "時計"}, {id: "battery", name: "バッテリー"}]
            Pill { required property var modelData; text: modelData.name; selected: ShellState.settings.bar[modelData.id]; onClicked: ShellState.setting("bar." + modelData.id, !ShellState.settings.bar[modelData.id]) }
        }
    }
    Rectangle { Layout.fillWidth: true; height: 1; color: ShellState.edge }
    RowLayout {
        Pill { text: "Dock"; selected: ShellState.settings.dock.enabled; onClicked: ShellState.setting("dock.enabled", !ShellState.settings.dock.enabled) }
        Text { text: ShellState.settings.dock.size + "px"; color: ShellState.muted }
        Pill { text: "−"; onClicked: ShellState.setting("dock.size", Math.max(24, ShellState.settings.dock.size - 4)) }
        Pill { text: "＋"; onClicked: ShellState.setting("dock.size", Math.min(64, ShellState.settings.dock.size + 4)) }
    }
    Text { text: "モニター"; color: ShellState.foreground; font.pixelSize: 16 }
    Repeater {
        model: ShellState.desktop.monitors
        RowLayout {
            required property var modelData
            Layout.fillWidth: true
            Text { text: modelData.label + "  " + modelData.name; color: modelData.focused ? ShellState.accent : ShellState.foreground; Layout.fillWidth: true }
            Pill { text: "バー"; selected: ShellState.outputOption(modelData.name, "bar"); onClicked: ShellState.setting("outputs." + modelData.name, {bar: !selected, dock: ShellState.outputOption(modelData.name, "dock")}) }
            Pill { text: "Dock"; selected: ShellState.outputOption(modelData.name, "dock"); onClicked: ShellState.setting("outputs." + modelData.name, {bar: ShellState.outputOption(modelData.name, "bar"), dock: !selected}) }
        }
    }
    Rectangle { Layout.fillWidth: true; height: 1; color: ShellState.edge }
    Text { text: "電源"; color: ShellState.foreground; font.pixelSize: 16 }
    Pill { text: "電源接続に合わせて切替"; selected: ShellState.settings.power.automatic; onClicked: ShellState.setting("power.automatic", !ShellState.settings.power.automatic) }
    Repeater {
        model: [{key: "ac", label: "電源接続"}, {key: "battery", label: "バッテリー"}]
        RowLayout {
            id: powerRow
            required property var modelData
            Text { text: powerRow.modelData.label; color: ShellState.muted; Layout.preferredWidth: 85 }
            Repeater {
                model: [{id: "power-saver", name: "省電力"}, {id: "balanced", name: "標準"}, {id: "performance", name: "性能"}]
                Pill { required property var modelData; text: modelData.name; selected: ShellState.settings.power[powerRow.modelData.key] === modelData.id; onClicked: ShellState.setting("power." + powerRow.modelData.key, modelData.id) }
            }
        }
    }
    Repeater {
        model: ShellState.system.battery.devices || []
        ColumnLayout {
            id: batteryRow
            required property var modelData
            Layout.fillWidth: true
            Text { text: modelData.name + (modelData.health === null || modelData.health === undefined ? "" : " · 健全度 " + modelData.health + "%") + (modelData.cycles === null || modelData.cycles === undefined ? "" : " · " + modelData.cycles + " cycles"); color: ShellState.foreground; font.pixelSize: 12 }
            RowLayout {
                visible: batteryRow.modelData.threshold !== null && batteryRow.modelData.threshold !== undefined
                Text { text: "充電上限 " + batteryRow.modelData.threshold + "%"; color: ShellState.muted }
                Repeater {
                    model: [60, 80, 100]
                    Pill { required property int modelData; text: modelData + "%"; selected: batteryRow.modelData.threshold === modelData; onClicked: ShellState.action("charge-limit", {device: batteryRow.modelData.name, limit: modelData}) }
                }
            }
        }
    }
}
