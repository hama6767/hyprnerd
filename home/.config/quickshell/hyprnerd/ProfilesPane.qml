import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
ColumnLayout {
    id: pane
    property string editing: ""
    property string deleting: ""
    property string restoring: ""
    function updateRow(profile, index, key, value) {
        const copy = JSON.parse(JSON.stringify(profile));
        copy.windows[index][key] = value;
        ShellState.action("workset-edit", copy);
    }
    spacing: 12
    Text { text: "作業セット"; color: ShellState.foreground; font.pixelSize: 20 }
    RowLayout {
        Field { id: name; placeholderText: "作業セット名"; text: "作業 " + (ShellState.profiles.length + 1); Layout.fillWidth: true; onAccepted: save.clicked(null) }
        Pill { id: save; text: "現在の配置を保存"; selected: true; onClicked: ShellState.action("workset-save", name.text) }
    }
    Repeater {
        model: ShellState.profiles
        ColumnLayout {
            id: profile
            required property var modelData
            Layout.fillWidth: true
            RowLayout {
                Text { text: profile.modelData.name; textFormat: Text.PlainText; color: ShellState.foreground; font.pixelSize: 15; Layout.fillWidth: true; elide: Text.ElideRight }
                Text { text: profile.modelData.windows.length + " apps"; color: ShellState.muted; font.pixelSize: 11 }
                Pill { text: pane.restoring === profile.modelData.id ? "起動中…" : "起動・配置"; selected: true; enabled: pane.restoring === ""; onClicked: { pane.restoring = profile.modelData.id; ShellState.action("workset-restore", profile.modelData.id, r => pane.restoring = ""); } }
                Pill { text: "編集"; selected: pane.editing === profile.modelData.id; onClicked: pane.editing = pane.editing === profile.modelData.id ? "" : profile.modelData.id }
                Pill { text: pane.deleting === profile.modelData.id ? "削除する" : "×"; textColor: ShellState.danger; onClicked: { if (pane.deleting === profile.modelData.id) { ShellState.action("workset-delete", profile.modelData.id); pane.deleting = ""; } else pane.deleting = profile.modelData.id; } }
            }
            ColumnLayout {
                visible: pane.editing === profile.modelData.id
                Layout.fillWidth: true
                Field { text: profile.modelData.name; Layout.fillWidth: true; onEditingFinished: { if (text !== profile.modelData.name) { const copy = JSON.parse(JSON.stringify(profile.modelData)); copy.name = text; ShellState.action("workset-edit", copy); } } }
                Repeater {
                    model: profile.modelData.windows
                    ColumnLayout {
                        id: windowRow
                        required property var modelData
                        required property int index
                        Layout.fillWidth: true
                        RowLayout {
                            Text { text: windowRow.modelData.class; textFormat: Text.PlainText; color: ShellState.accent; Layout.fillWidth: true; elide: Text.ElideRight }
                            Pill { text: windowRow.modelData.floating ? "自由配置" : "タイル"; onClicked: pane.updateRow(profile.modelData, windowRow.index, "floating", !windowRow.modelData.floating) }
                            Pill { text: "−"; onClicked: pane.updateRow(profile.modelData, windowRow.index, "group", Math.max(1, windowRow.modelData.group - 1)) }
                            Text { text: windowRow.modelData.group; color: ShellState.foreground }
                            Pill { text: "＋"; onClicked: pane.updateRow(profile.modelData, windowRow.index, "group", windowRow.modelData.group + 1) }
                        }
                        RowLayout {
                            ComboBox {
                                Layout.fillWidth: true
                                model: ShellState.catalog
                                textRole: "name"; valueRole: "id"
                                currentIndex: ShellState.catalog.findIndex(a => a.id === windowRow.modelData.app)
                                displayText: currentIndex < 0 ? "起動するアプリを選択" : currentText
                                onActivated: pane.updateRow(profile.modelData, windowRow.index, "app", currentValue)
                            }
                            ComboBox {
                                Layout.preferredWidth: 155
                                model: ShellState.desktop.monitors
                                textRole: "name"; valueRole: "name"
                                currentIndex: ShellState.desktop.monitors.findIndex(m => m.name === windowRow.modelData.output)
                                displayText: currentIndex < 0 ? windowRow.modelData.output + " (未接続)" : currentText
                                onActivated: { const copy = JSON.parse(JSON.stringify(profile.modelData)); copy.windows[windowRow.index].output = currentValue; copy.windows[windowRow.index].identity = ["", "", ""]; ShellState.action("workset-edit", copy); }
                            }
                        }
                    }
                }
            }
            Rectangle { Layout.fillWidth: true; height: 1; color: ShellState.edge }
        }
    }
}
