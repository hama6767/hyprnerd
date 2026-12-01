import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import Quickshell.Services.Mpris

ColumnLayout {
    id: dashboard
    required property var shell
    spacing: 14
    Text { text: "クイック操作"; color: ShellState.foreground; font.family: ShellState.font; font.pixelSize: 18; font.bold: true }
    RowLayout {
        spacing: 6
        Pill { text: "󰖩 接続"; hint: ShellState.system.network.name; quiet: false; onClicked: shell.showPanel("connections") }
        Pill { text: "󰂯 Bluetooth"; quiet: false; onClicked: shell.showPanel("connections") }
        Pill { text: "󰂛 通知"; selected: ShellState.system.dnd || false; hint: "通知を一時停止"; onClicked: ShellState.action("dnd") }
    }
    ControlSlider { Layout.fillWidth: true; label: "󰕾 音量"; value: ShellState.volume; onChanged: amount => { if (ShellState.audio) ShellState.audio.volume = amount / 100; } }
    RowLayout {
        Pill { text: ShellState.audio && ShellState.audio.muted ? "󰝟 消音中" : "󰕾 消音"; selected: ShellState.audio ? ShellState.audio.muted : false; onClicked: { if (ShellState.audio) ShellState.audio.muted = !ShellState.audio.muted; } }
        Pill { text: "󰍬 マイク"; selected: ShellState.microphone ? ShellState.microphone.muted : false; hint: "クリックでマイクのミュートを切替"; onClicked: { if (ShellState.microphone) ShellState.microphone.muted = !ShellState.microphone.muted; } }
        Pill { text: "詳細"; onClicked: ShellState.action("mixer") }
    }
    ControlSlider {
        Layout.fillWidth: true; visible: ShellState.system.brightness !== null && ShellState.system.brightness !== undefined
        label: "󰃠 明るさ"; value: ShellState.system.brightness || 0
        onChanged: amount => { brightness.amount = Math.round(amount); brightness.restart(); }
        Timer { id: brightness; property int amount; interval: 120; onTriggered: ShellState.action("brightness", amount) }
    }
    RowLayout {
        Pill { text: "󰖔 夜間"; selected: ShellState.system.nightlight || false; hint: "ナイトライト"; onClicked: ShellState.action("nightlight") }
        Pill { text: "󰅶 起動を維持"; selected: ShellState.system.idleInhibited || false; hint: "自動ロック／スリープを一時停止"; onClicked: ShellState.action("idle") }
        Pill { text: "󰐹 発表"; selected: ShellState.presentation; onClicked: ShellState.action("presentation") }
    }
    Rectangle { Layout.fillWidth: true; height: 1; color: ShellState.edge }
    ColumnLayout {
        visible: ShellState.system.battery.present
        Text { text: "󰁹  " + (ShellState.system.battery.percent === null ? "--" : ShellState.system.battery.percent) + "%  ·  " + (ShellState.system.battery.status || ""); color: ShellState.system.battery.critical ? ShellState.danger : ShellState.accent; font.pixelSize: 16; font.family: ShellState.font }
        Text { visible: !!ShellState.system.battery.minutes; text: (ShellState.system.battery.charging ? "満充電まで " : "残り約 ") + Math.floor((ShellState.system.battery.minutes || 0) / 60) + "時間 " + ((ShellState.system.battery.minutes || 0) % 60) + "分"; color: ShellState.muted; font.pixelSize: 12 }
    }
    RowLayout {
        visible: !!ShellState.system.profile
        Repeater {
            model: [{id: "power-saver", label: "省電力"}, {id: "balanced", label: "バランス"}, {id: "performance", label: "性能優先"}]
            Pill { required property var modelData; text: modelData.label; selected: ShellState.system.profile === modelData.id; onClicked: ShellState.action("profile", modelData.id) }
        }
    }
    Text { text: "CPU " + ShellState.system.cpu + "%   RAM " + ShellState.system.memory + "%   SSD " + ShellState.system.disk + "%" + (ShellState.system.temperature ? "   " + ShellState.system.temperature + "°" : ""); color: ShellState.muted; font.family: ShellState.font; font.pixelSize: 12 }
    Rectangle { Layout.fillWidth: true; height: 1; color: ShellState.edge }
    ColumnLayout {
        visible: ShellState.player !== null
        Text { Layout.fillWidth: true; text: ShellState.player ? ShellState.player.trackTitle || ShellState.player.identity : ""; elide: Text.ElideRight; color: ShellState.foreground; font.pixelSize: 14; textFormat: Text.PlainText }
        Text { Layout.fillWidth: true; text: ShellState.player ? ShellState.player.trackArtist : ""; elide: Text.ElideRight; color: ShellState.muted; font.pixelSize: 12; textFormat: Text.PlainText }
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            Pill { text: "󰒮"; onClicked: { if (ShellState.player && ShellState.player.canGoPrevious) ShellState.player.previous(); } }
            Pill { text: ShellState.player && ShellState.player.playbackState === MprisPlaybackState.Playing ? "󰏤" : "󰐊"; selected: true; onClicked: { if (ShellState.player && ShellState.player.canTogglePlaying) ShellState.player.togglePlaying(); } }
            Pill { text: "󰒭"; onClicked: { if (ShellState.player && ShellState.player.canGoNext) ShellState.player.next(); } }
        }
    }
    RowLayout {
        Pill { text: "󰍹 配置"; onClicked: ShellState.action("displays") }
        Pill { text: "󰒓 設定"; onClicked: shell.showPanel("settings") }
        Pill { text: "󰌾"; hint: "ロック"; onClicked: ShellState.action("lock") }
        Pill { text: "⏻"; hint: "電源メニュー"; onClicked: ShellState.action("power") }
    }
}
