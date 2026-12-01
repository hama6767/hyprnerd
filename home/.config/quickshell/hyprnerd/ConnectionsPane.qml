import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell.Networking
import Quickshell.Bluetooth

ColumnLayout {
    id: pane
    property string error: ""
    property var adapter: Bluetooth.defaultAdapter
    property var selectedNetwork: null
    spacing: 10
    RowLayout {
        Text { text: "Wi-Fi"; color: ShellState.foreground; font.pixelSize: 18; Layout.fillWidth: true }
        Pill { text: Networking.wifiEnabled ? "オン" : "オフ"; selected: Networking.wifiEnabled; onClicked: Networking.wifiEnabled = !Networking.wifiEnabled }
    }
    Text { visible: !Networking.wifiHardwareEnabled; text: "無線LANが無効、またはアダプターがありません"; color: ShellState.muted; font.pixelSize: 12 }
    Repeater {
        model: Networking.devices.values.filter(d => d instanceof WifiDevice)
        ColumnLayout {
            required property var modelData
            Layout.fillWidth: true
            Component.onCompleted: modelData.scannerEnabled = true
            Component.onDestruction: modelData.scannerEnabled = false
            Text { text: modelData.name; color: ShellState.muted; font.pixelSize: 11 }
            Repeater {
                model: modelData.networks.values.slice().sort((a,b) => Number(b.connected) - Number(a.connected) || b.signalStrength - a.signalStrength).slice(0, 15)
                RowLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    Text { text: (modelData.connected ? "● " : "") + modelData.name; textFormat: Text.PlainText; color: modelData.connected ? ShellState.accent : ShellState.foreground; elide: Text.ElideRight; Layout.fillWidth: true }
                    Text { text: modelData.signalStrength + "%"; color: ShellState.muted; font.pixelSize: 11 }
                    Pill {
                        text: modelData.stateChanging ? "接続中…" : modelData.connected ? "切断" : "接続"
                        onClicked: {
                            pane.error = "";
                            if (modelData.connected) modelData.disconnect();
                            else if (modelData.known || modelData.security === WifiSecurityType.Open || modelData.security === WifiSecurityType.Owe) modelData.connect();
                            else pane.selectedNetwork = modelData;
                        }
                    }
                    Connections { target: modelData; function onConnectionFailed(reason) { pane.error = "接続できませんでした: " + reason; } }
                }
            }
        }
    }
    ColumnLayout {
        visible: pane.selectedNetwork !== null
        Layout.fillWidth: true
        Text { text: pane.selectedNetwork ? pane.selectedNetwork.name : ""; textFormat: Text.PlainText; color: ShellState.accent }
        Field { id: password; placeholderText: "Wi-Fiパスワード"; echoMode: TextInput.Password; Layout.fillWidth: true; onAccepted: connectButton.connectWifi() }
        RowLayout {
            Pill {
                id: connectButton; text: "接続"; selected: true
                function connectWifi() { if (pane.selectedNetwork) { pane.selectedNetwork.connectWithPsk(password.text); password.clear(); pane.selectedNetwork = null; } }
                onClicked: connectWifi()
            }
            Pill { text: "キャンセル"; onClicked: { password.clear(); pane.selectedNetwork = null; } }
        }
    }
    Pill { text: "有線・VPN・802.1X"; onClicked: ShellState.action("network") }
    Rectangle { Layout.fillWidth: true; height: 1; color: ShellState.edge }
    RowLayout {
        Text { text: "Bluetooth"; color: ShellState.foreground; font.pixelSize: 18; Layout.fillWidth: true }
        Pill { text: pane.adapter && pane.adapter.enabled ? "オン" : "オフ"; selected: pane.adapter ? pane.adapter.enabled : false; onClicked: { if (pane.adapter) pane.adapter.enabled = !pane.adapter.enabled; } }
        Pill { text: pane.adapter && pane.adapter.discovering ? "検索中" : "検索"; onClicked: { if (pane.adapter) pane.adapter.discovering = !pane.adapter.discovering; } }
    }
    Text { visible: !pane.adapter; text: "Bluetoothアダプターがありません"; color: ShellState.muted; font.pixelSize: 12 }
    Repeater {
        model: Bluetooth.devices.values.filter(d => d.paired || (pane.adapter && pane.adapter.discovering)).slice(0, 16)
        RowLayout {
            required property var modelData
            Layout.fillWidth: true
            Text { text: modelData.name + (modelData.batteryAvailable ? "  " + Math.round(modelData.battery * 100) + "%" : ""); textFormat: Text.PlainText; color: modelData.connected ? ShellState.accent : ShellState.foreground; elide: Text.ElideRight; Layout.fillWidth: true }
            Pill { text: modelData.pairing ? "登録中…" : modelData.connected ? "切断" : modelData.paired ? "接続" : "登録"; onClicked: { if (modelData.connected) modelData.disconnect(); else if (modelData.paired) modelData.connect(); else ShellState.action("bt-agent", "", r => { if (r.ok) modelData.pair(); }); } }
            Pill { visible: modelData.paired; text: modelData.trusted ? "信頼済" : "信頼"; selected: modelData.trusted; onClicked: modelData.trusted = !modelData.trusted }
        }
    }
    ColumnLayout {
        visible: !!ShellState.pairing.id
        Layout.fillWidth: true
        Text { text: ShellState.pairing.device || ""; color: ShellState.foreground }
        Text { text: ShellState.pairing.code || ""; color: ShellState.accent; font.pixelSize: 24; font.family: ShellState.font }
        Field { id: pin; visible: ["RequestPinCode", "RequestPasskey"].includes(ShellState.pairing.kind); placeholderText: "PIN / パスキー"; Layout.fillWidth: true }
        RowLayout {
            Pill { text: "許可"; selected: true; onClicked: { ShellState.action("bt-answer", {id: ShellState.pairing.id, kind: ShellState.pairing.kind, accept: true, code: pin.text}); pin.clear(); } }
            Pill { text: "拒否"; onClicked: { ShellState.action("bt-answer", {id: ShellState.pairing.id, kind: ShellState.pairing.kind, accept: false}); pin.clear(); } }
        }
    }
    Text { visible: pane.error !== ""; text: pane.error; color: ShellState.danger; wrapMode: Text.Wrap; Layout.fillWidth: true }
    Component.onDestruction: { if (pane.adapter && pane.adapter.discovering) pane.adapter.discovering = false; }
}
