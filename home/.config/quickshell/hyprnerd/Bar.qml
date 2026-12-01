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
    property bool compact: width < 1400 || ShellState.settings.bar.compact
    property int currentGroup: ShellState.desktop.scope === "monitor" ? (monitor.current || 1) : ShellState.desktop.current
    property date now: new Date()
    property var visibleGroups: {
        const groups = ShellState.desktop.scope === "monitor" ? (bar.monitor.groups || []) : ShellState.desktop.groups;
        const count = compact ? 3 : 7;
        const index = Math.max(0, groups.findIndex(g => g.id === bar.currentGroup));
        const start = Math.max(0, Math.min(index - Math.floor(count / 2), groups.length - count));
        return groups.slice(start, start + count);
    }
    function openPanel(page) {
        const already = shell.popupScreen === bar.screen.name && shell.popupPage === page;
        shell.popupScreen = screen.name; shell.popupPage = already ? "" : page;
    }
    anchors { top: true; left: true; right: true }
    implicitHeight: ShellState.settings.bar.height
    exclusiveZone: implicitHeight
    color: "transparent"
    visible: ShellState.barsVisible && monitor.showBar && ShellState.outputOption(modelData.name, "bar")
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
                Pill { text: ""; textSize: 18; textColor: ShellState.accent; hint: "アプリ"; onClicked: mouse => bar.openPanel("apps") }
                Pill { text: "󰣆"; hint: "メニュー"; onClicked: bar.openPanel("apps") }
                Text { visible: ShellState.system.caps || false; text: "CAPS"; color: ShellState.danger; font.family: ShellState.font; font.pixelSize: 11 }
                Text {
                    Layout.fillWidth: true; Layout.minimumWidth: 0; Layout.maximumWidth: bar.compact ? 100 : 240
                    visible: ShellState.settings.bar.title && !ShellState.presentation; text: bar.monitor.title; textFormat: Text.PlainText; elide: Text.ElideRight
                    color: ShellState.muted; font.family: ShellState.font; font.pixelSize: 11
                }
            }
            RowLayout {
                spacing: 4
                Pill { text: bar.monitor.label || "·"; selected: bar.monitor.focused; hint: screen.name; onClicked: ShellState.action("displays") }
                Rectangle { width: 1; height: 14; color: ShellState.edge }
                Repeater {
                    model: bar.visibleGroups
                    Pill {
                        required property var modelData
                        text: modelData.id + "  " + (modelData.apps.slice(0, bar.compact ? 1 : 3).map(a => a.icon + (a.count > 1 ? "×" + a.count : "")).join(" ") || "·") + (modelData.apps.length > (bar.compact ? 1 : 3) ? " +" : "")
                        selected: modelData.id === bar.currentGroup
                        textColor: selected ? ShellState.background : modelData.apps.length ? ShellState.foreground : ShellState.muted
                        hint: "ワークスペース " + modelData.id
                        onClicked: mouse => ShellState.action(mouse.button === Qt.RightButton ? "move" : "desktop", mouse.button === Qt.RightButton ? modelData.id : {group: modelData.id, output: bar.screen.name})
                        onScrolled: delta => ShellState.action(delta > 0 ? "previous" : "next", bar.screen.name)
                    }
                }
                Pill { text: "＋"; hint: "新しいワークスペース"; onClicked: ShellState.action("new", bar.screen.name) }
                Pill { text: "󰍉"; hint: "全ワークスペースとアプリ一覧"; onClicked: bar.openPanel("workspaces") }
            }
            RowLayout {
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.minimumWidth: 0; Layout.maximumWidth: 100000; spacing: 2
                Item { Layout.fillWidth: true }
                Text { visible: !ShellState.online && !ShellState.testMode; text: "再接続中"; color: ShellState.danger; font.pixelSize: 10 }
                Pill { visible: ShellState.settings.bar.weather && !bar.compact; text: (ShellState.weather.icon || "󰖐") + " " + (ShellState.weather.temperature === undefined ? "--" : ShellState.weather.temperature) + "°"; onClicked: bar.openPanel("weather") }
                Pill { visible: ShellState.presentation; text: "󰐹"; selected: true; onClicked: ShellState.action("presentation") }
                Pill { text: ShellState.desktop.mode === "floating" ? (bar.compact ? "󱒄" : "󱒄 Window") : ShellState.desktop.layout === "scrolling" ? (bar.compact ? "↔" : "↔ Scroll") : (bar.compact ? "󰙀" : "󰙀 Tile"); hint: "タイル／自由配置を切替"; onClicked: ShellState.action("mode") }
                Pill { visible: ShellState.settings.bar.network; text: ShellState.system.network.connected ? ShellState.system.network.wireless ? "󰖩" : "󰈀" : "󰖪"; hint: ShellState.system.network.name; onClicked: bar.openPanel("connections") }
                Pill {
                    visible: ShellState.settings.bar.audio
                    text: (ShellState.audio && ShellState.audio.muted ? "󰝟" : "󰕾") + (bar.compact ? "" : " " + ShellState.volume)
                    hint: "音量 · スクロールで調節 · 右クリックで消音"
                    onClicked: mouse => { if (mouse.button === Qt.RightButton && ShellState.audio) ShellState.audio.muted = !ShellState.audio.muted; else bar.openPanel("dashboard"); }
                    onScrolled: delta => ShellState.changeVolume(delta > 0 ? .05 : -.05)
                }
                Pill {
                    visible: ShellState.system.battery.present && ShellState.settings.bar.battery
                    text: (ShellState.system.battery.charging ? "󰂄 " : "󰁹 ") + (ShellState.system.battery.percent === null ? "--" : ShellState.system.battery.percent) + "%"
                    textColor: ShellState.system.battery.critical ? ShellState.danger : ShellState.accent
                    hint: (ShellState.system.battery.status || "") + " · 詳細と省電力設定"
                    onClicked: bar.openPanel("dashboard")
                }
                Repeater {
                    model: ShellState.settings.bar.tray ? SystemTray.items : null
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
                Pill { text: "󰂚" + (!ShellState.presentation && Number(ShellState.system.notifications) > 0 ? " " + ShellState.system.notifications : ""); selected: ShellState.system.dnd || false; hint: "通知センター · 右クリックで通知停止"; onClicked: mouse => ShellState.action(mouse.button === Qt.RightButton ? "dnd" : "notifications") }
                Pill { visible: ShellState.settings.bar.clock; text: Qt.formatDateTime(bar.now, bar.compact ? "HH:mm" : "ddd d MMM  HH:mm"); hint: "カレンダー"; onClicked: bar.openPanel("calendar") }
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
        implicitWidth: Math.min(bar.width - 16, shell.popupPage === "calendar" ? 352 : ["workspaces", "profiles"].includes(shell.popupPage) ? 680 : 460)
        implicitHeight: Math.min(bar.screen.height - bar.height - 28, popupContent.implicitHeight + 36)
        color: "transparent"
        visible: shell.popupScreen === bar.screen.name && shell.popupPage !== ""
        HyprlandFocusGrab { active: popup.visible && !ShellState.testMode; windows: [popup, bar]; onCleared: shell.popupPage = "" }
        Rectangle {
            anchors.fill: parent; radius: 16; color: ShellState.background; border.color: ShellState.edge; border.width: 1
            focus: true
            Keys.onEscapePressed: shell.popupPage = ""
            ScrollView {
                anchors.fill: parent; anchors.margins: 18; contentWidth: availableWidth; clip: true
                ColumnLayout {
                    id: popupContent; width: parent.width; spacing: 12
                    Loader {
                        Layout.fillWidth: true
                        sourceComponent: ({calendar: calendarComponent, dashboard: dashboardComponent, apps: appsComponent, workspaces: workspacesComponent, connections: connectionsComponent, weather: weatherComponent, settings: settingsComponent, profiles: profilesComponent})[shell.popupPage] || null
                    }
                    Text { visible: ShellState.message !== ""; text: ShellState.message; textFormat: Text.PlainText; color: ShellState.messageError ? ShellState.danger : ShellState.accent; wrapMode: Text.Wrap; Layout.fillWidth: true; font.pixelSize: 12; MouseArea { anchors.fill: parent; onClicked: ShellState.message = "" } }
                }
            }
            Component { id: calendarComponent; CalendarPane {} }
            Component { id: dashboardComponent; Dashboard { shell: bar.shell } }
            Component { id: appsComponent; AppsPane { shell: bar.shell } }
            Component { id: workspacesComponent; WorkspacesPane {} }
            Component { id: connectionsComponent; ConnectionsPane {} }
            Component { id: weatherComponent; WeatherPane {} }
            Component { id: settingsComponent; SettingsPane {} }
            Component { id: profilesComponent; ProfilesPane {} }
        }
    }
}
