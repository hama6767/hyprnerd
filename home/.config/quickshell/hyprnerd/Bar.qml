import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import Quickshell.Services.SystemTray

PanelWindow {
    id: bar
    required property var shell
    required property var modelData
    screen: modelData
    property var monitor: ShellState.monitor(modelData.name)
    property bool compact: width < 1400
    property date now: new Date()
    property var visibleGroups: {
        const groups = ShellState.desktop.groups;
        const count = compact ? 3 : 7;
        const index = Math.max(0, groups.findIndex(g => g.id === ShellState.desktop.current));
        const start = Math.max(0, Math.min(index - Math.floor(count / 2), groups.length - count));
        return groups.slice(start, start + count);
    }
    function openPanel(page) {
        const already = shell.popupScreen === bar.screen.name && shell.popupPage === page;
        shell.popupScreen = screen.name; shell.popupPage = already ? "" : page;
    }
    anchors { top: true; left: true; right: true }
    implicitHeight: 38
    exclusiveZone: 38
    color: "transparent"
    visible: ShellState.barsVisible && monitor.showBar
    WlrLayershell.namespace: "hyprnerd-bar"
    WlrLayershell.layer: WlrLayer.Top
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
    Timer { interval: 1000; repeat: true; running: true; onTriggered: bar.now = new Date() }
    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(ShellState.background.r, ShellState.background.g, ShellState.background.b, .93)
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: bar.monitor.focused ? ShellState.edge : Qt.rgba(ShellState.edge.r, ShellState.edge.g, ShellState.edge.b, .4) }
        RowLayout {
            anchors.fill: parent; anchors.leftMargin: 9; anchors.rightMargin: 9; spacing: 6
            RowLayout {
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.minimumWidth: 0; Layout.maximumWidth: 100000; spacing: 3
                Pill { text: ""; textSize: 18; textColor: ShellState.accent; hint: "左: アプリ一覧 · 右: ショートカット"; onClicked: mouse => mouse.button === Qt.RightButton ? bar.openPanel("apps") : ShellState.action("launcher") }
                Pill { text: "󰣆"; hint: "アプリ・設定・壁紙"; onClicked: bar.openPanel("apps") }
                Text { visible: ShellState.system.caps || false; text: "CAPS"; color: ShellState.danger; font.family: ShellState.font; font.pixelSize: 11 }
                Text {
                    Layout.fillWidth: true; Layout.minimumWidth: 0; Layout.maximumWidth: bar.compact ? 100 : 240
                    text: bar.monitor.title; textFormat: Text.PlainText; elide: Text.ElideRight
                    color: ShellState.muted; font.family: ShellState.font; font.pixelSize: 11
                }
            }
            RowLayout {
                spacing: 4
                Pill { text: bar.monitor.label || "·"; selected: bar.monitor.focused; hint: screen.name + " · 選択中の画面は水色"; onClicked: ShellState.action("displays") }
                Rectangle { width: 1; height: 14; color: ShellState.edge }
                Repeater {
                    model: bar.visibleGroups
                    Pill {
                        required property var modelData
                        text: modelData.id + "  " + (modelData.apps.slice(0, bar.compact ? 1 : 3).map(a => a.icon + (a.count > 1 ? "×" + a.count : "")).join(" ") || "·") + (modelData.apps.length > (bar.compact ? 1 : 3) ? " +" : "")
                        selected: modelData.id === ShellState.desktop.current
                        textColor: selected ? ShellState.background : modelData.apps.length ? ShellState.foreground : ShellState.muted
                        hint: "ワークスペース " + modelData.id + "\n" + modelData.apps.map(a => a.name + " ×" + a.count).join(" · ") + "\n左: 全画面を切替 · 右: ウィンドウを移動"
                        onClicked: mouse => ShellState.action(mouse.button === Qt.RightButton ? "move" : "desktop", modelData.id)
                        onScrolled: delta => ShellState.action(delta > 0 ? "previous" : "next")
                    }
                }
                Pill { text: "＋"; hint: "新しいワークスペース"; onClicked: ShellState.action("new") }
                Pill { text: "󰍉"; hint: "全ワークスペースとアプリ一覧"; onClicked: bar.openPanel("workspaces") }
            }
            RowLayout {
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.minimumWidth: 0; Layout.maximumWidth: 100000; spacing: 2
                Item { Layout.fillWidth: true }
                Text { visible: !ShellState.online && !ShellState.testMode; text: "再接続中"; color: ShellState.danger; font.pixelSize: 10 }
                Pill { text: ShellState.desktop.mode === "floating" ? (bar.compact ? "󱒄" : "󱒄 Window") : (bar.compact ? "󰙀" : "󰙀 Tile"); hint: "タイル／自由配置を切替"; onClicked: ShellState.action("mode") }
                Pill { text: ShellState.system.network.connected ? ShellState.system.network.wireless ? "󰖩" : "󰈀" : "󰖪"; hint: ShellState.system.network.name; onClicked: bar.openPanel("dashboard") }
                Pill {
                    text: (ShellState.audio && ShellState.audio.muted ? "󰝟" : "󰕾") + (bar.compact ? "" : " " + ShellState.volume)
                    hint: "音量 · スクロールで調節 · 右クリックで消音"
                    onClicked: mouse => { if (mouse.button === Qt.RightButton && ShellState.audio) ShellState.audio.muted = !ShellState.audio.muted; else bar.openPanel("dashboard"); }
                    onScrolled: delta => ShellState.changeVolume(delta > 0 ? .05 : -.05)
                }
                Pill {
                    visible: ShellState.system.battery.present
                    text: (ShellState.system.battery.charging ? "󰂄 " : "󰁹 ") + (ShellState.system.battery.percent === null ? "--" : ShellState.system.battery.percent) + "%"
                    textColor: ShellState.system.battery.critical ? ShellState.danger : ShellState.accent
                    hint: (ShellState.system.battery.status || "") + " · 詳細と省電力設定"
                    onClicked: bar.openPanel("dashboard")
                }
                Repeater {
                    model: SystemTray.items
                    Rectangle {
                        id: trayItem
                        required property var modelData
                        implicitWidth: 26; implicitHeight: 28; radius: 7; color: trayMouse.containsMouse ? ShellState.surface : "transparent"
                        Image { anchors.centerIn: parent; source: trayItem.modelData.icon; width: 17; height: 17; sourceSize.width: 24; sourceSize.height: 24 }
                        MouseArea {
                            id: trayMouse; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton; cursorShape: Qt.PointingHandCursor
                            onClicked: mouse => {
                                if (mouse.button === Qt.RightButton || trayItem.modelData.onlyMenu) { const point = trayItem.mapToItem(bar.contentItem, 0, trayItem.height); trayItem.modelData.display(bar, point.x, point.y); }
                                else if (mouse.button === Qt.MiddleButton) trayItem.modelData.secondaryActivate();
                                else trayItem.modelData.activate();
                            }
                            onWheel: wheel => trayItem.modelData.scroll(wheel.angleDelta.y, false)
                        }
                        HoverHint { target: trayItem; hovered: trayMouse.containsMouse && !trayMouse.pressed; text: trayItem.modelData.tooltipTitle || trayItem.modelData.title }
                    }
                }
                Pill { text: "󰂚" + (Number(ShellState.system.notifications) > 0 ? " " + ShellState.system.notifications : ""); selected: ShellState.system.dnd || false; hint: "通知センター · 右クリックで通知停止"; onClicked: mouse => ShellState.action(mouse.button === Qt.RightButton ? "dnd" : "notifications") }
                Pill { text: Qt.formatDateTime(bar.now, bar.compact ? "HH:mm" : "ddd d MMM  HH:mm"); hint: "カレンダー"; onClicked: bar.openPanel("calendar") }
                Pill { text: "󰒓"; hint: "クイック操作"; onClicked: bar.openPanel("dashboard") }
                Pill { text: "⏻"; hint: "電源メニュー"; onClicked: ShellState.action("power") }
            }
        }
    }
    PanelWindow {
        id: popup
        screen: bar.screen
        anchors { top: true; left: true }
        margins.left: shell.popupPage === "workspaces" ? Math.max(10, bar.width / 2 - width / 2) : shell.popupPage === "apps" ? 8 : bar.width - width - 8
        margins.top: bar.height + 6
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.namespace: "hyprnerd-panel"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand
        implicitWidth: shell.popupPage === "calendar" ? 352 : shell.popupPage === "workspaces" ? 500 : 440
        implicitHeight: Math.min(720, popupContent.implicitHeight + 36)
        color: "transparent"
        visible: shell.popupScreen === bar.screen.name && shell.popupPage !== "" && bar.visible
        HyprlandFocusGrab { active: popup.visible && !ShellState.testMode; windows: [popup, bar]; onCleared: shell.popupPage = "" }
        Rectangle {
            anchors.fill: parent; radius: 16; color: ShellState.background; border.color: ShellState.edge; border.width: 1
            focus: true
            Keys.onEscapePressed: shell.popupPage = ""
            ColumnLayout {
                id: popupContent; anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 18; spacing: 12
                CalendarPane { visible: shell.popupPage === "calendar"; Layout.alignment: Qt.AlignHCenter }
                Dashboard { visible: shell.popupPage === "dashboard"; Layout.fillWidth: true }
                ColumnLayout {
                    visible: shell.popupPage === "apps"; Layout.fillWidth: true; spacing: 10
                    Text { text: "HYPRNERD"; color: ShellState.accent; font.family: ShellState.font; font.pixelSize: 18; font.letterSpacing: 3 }
                    Text { text: "いつもの操作を、ここから。"; color: ShellState.muted; font.pixelSize: 12 }
                    GridLayout {
                        columns: 3; columnSpacing: 8; rowSpacing: 8
                        Repeater {
                            model: [{text: " Terminal", action: "terminal"}, {text: " Files", action: "files"}, {text: " Browser", action: "browser"}, {text: "󰍉 Overview", action: "overview"}, {text: "󰸉 壁紙", action: "wallpaper"}, {text: "󰔎 配色", action: "theme"}, {text: "󰈈 黒い壁紙", action: "privacy"}, {text: "󰌌 キー配列", action: "keyboard"}, {text: "󰋖 ヘルプ", action: "help"}]
                            Pill { required property var modelData; text: modelData.text; quiet: false; onClicked: { shell.popupPage = ""; ShellState.action(modelData.action); } }
                        }
                    }
                }
                ColumnLayout {
                    visible: shell.popupPage === "workspaces"; Layout.fillWidth: true
                    RowLayout {
                        Text { text: "ワークスペース"; color: ShellState.foreground; font.pixelSize: 18; font.bold: true; Layout.fillWidth: true }
                        Pill { text: "＋ 追加"; onClicked: ShellState.action("new") }
                    }
                    Text { text: "全モニター連動 · 右クリックでウィンドウを移動"; color: ShellState.muted; font.pixelSize: 11 }
                    ScrollView {
                        Layout.fillWidth: true; Layout.preferredHeight: Math.min(520, groupsColumn.implicitHeight)
                        clip: true; contentWidth: availableWidth
                        ColumnLayout {
                            id: groupsColumn; width: parent.width; spacing: 10
                            Repeater {
                                model: ShellState.desktop.groups
                                ColumnLayout {
                                    required property var modelData
                                    Layout.fillWidth: true
                                    Pill {
                                        Layout.fillWidth: true; text: modelData.id + "   " + (ShellState.summary(modelData) || "空のワークスペース"); selected: modelData.id === ShellState.desktop.current
                                        onClicked: mouse => { ShellState.action(mouse.button === Qt.RightButton ? "move" : "desktop", modelData.id); shell.popupPage = ""; }
                                    }
                                    Repeater {
                                        model: modelData.windows
                                        Rectangle {
                                            required property var modelData
                                            Layout.fillWidth: true; implicitHeight: 28; radius: 5; color: appMouse.containsMouse ? ShellState.surface : "transparent"
                                            Text { anchors.fill: parent; anchors.leftMargin: 10; verticalAlignment: Text.AlignVCenter; text: modelData.app + "  ·  " + modelData.title; textFormat: Text.PlainText; elide: Text.ElideRight; color: ShellState.muted; font.pixelSize: 12 }
                                            MouseArea { id: appMouse; anchors.fill: parent; hoverEnabled: true; onClicked: { ShellState.action("focus", modelData.address); shell.popupPage = ""; } }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
