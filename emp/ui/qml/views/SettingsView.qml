import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import "../components"

Item {
    id: settingsView
    required property var theme
    required property var bridge

    readonly property var accentPalette: ["#38BDF8", "#22D3EE", "#A78BFA", "#34D399", "#F472B6", "#FB923C"]
    property string shortcutProfile: "VLC Classic"
    property var shortcutsList: []

    function refreshShortcuts() {
        shortcutProfile = bridge.getShortcutProfile()
        shortcutsList = bridge.getShortcuts()
    }

    Component.onCompleted: refreshShortcuts()
    Connections {
        target: bridge
        function onShortcutsChanged() { settingsView.refreshShortcuts() }
    }

    Flickable {
        anchors.fill: parent
        contentHeight: col.implicitHeight + 20
        clip: true

        ColumnLayout {
            id: col
            width: parent.width
            spacing: 14

            Text {
                text: "⌘ Settings & Liquid Glass Appearance"
                color: settingsView.theme.textPrimary
                font.pixelSize: 20; font.bold: true
            }

            GlassPanel {
                Layout.fillWidth: true; Layout.preferredHeight: 165
                theme: settingsView.theme; material: "primary"
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 18; spacing: 12
                    Text { text: "Theme & Accent Color"; color: settingsView.theme.textPrimary; font.pixelSize: 14; font.bold: true }

                    RowLayout {
                        spacing: 12
                        GlassButton {
                            theme: settingsView.theme
                            active: settingsView.theme.darkMode
                            text: "Midnight Dark"
                            onClicked: settingsView.theme.darkMode = true
                        }
                        GlassButton {
                            theme: settingsView.theme
                            active: !settingsView.theme.darkMode
                            text: "Frosted Light"
                            onClicked: settingsView.theme.darkMode = false
                        }
                    }

                    RowLayout {
                        spacing: 10
                        Text { text: "Accent:"; color: settingsView.theme.textSecondary; font.pixelSize: 12 }
                        Repeater {
                            model: settingsView.accentPalette
                            delegate: Rectangle {
                                required property string modelData
                                width: 28; height: 28; radius: 14
                                color: modelData
                                border.width: settingsView.theme.accentColor == modelData ? 3 : 1
                                border.color: "#FFFFFF"
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: settingsView.theme.accentColor = modelData
                                }
                            }
                        }
                    }
                }
            }

            GlassPanel {
                Layout.fillWidth: true; Layout.preferredHeight: 170
                theme: settingsView.theme; material: "secondary"
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 18; spacing: 10
                    Text { text: "Performance & Accessibility"; color: settingsView.theme.textPrimary; font.pixelSize: 14; font.bold: true }

                    Switch {
                        text: "Enable Liquid Glass Transparency & Blur"
                        checked: settingsView.theme.transparencyEnabled
                        onToggled: settingsView.theme.transparencyEnabled = checked
                    }
                    Switch {
                        text: "Performance Mode (Disable heavy shadows)"
                        checked: settingsView.theme.performanceMode
                        onToggled: settingsView.theme.performanceMode = checked
                    }
                    Switch {
                        text: "Reduced Motion (Disable spring/visualizer animations)"
                        checked: settingsView.theme.reducedMotion
                        onToggled: settingsView.theme.reducedMotion = checked
                    }
                }
            }

            GlassPanel {
                Layout.fillWidth: true; Layout.preferredHeight: 300
                theme: settingsView.theme; material: "primary"
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 18; spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Keyboard Shortcuts Profile (" + settingsView.shortcutProfile + ")"; color: settingsView.theme.textPrimary; font.pixelSize: 14; font.bold: true }
                        Item { Layout.fillWidth: true }
                        GlassButton {
                            theme: settingsView.theme; implicitHeight: 30
                            active: settingsView.shortcutProfile === "VLC Classic"
                            text: "VLC Classic"
                            onClicked: bridge.setShortcutProfile("VLC Classic")
                        }
                        GlassButton {
                            theme: settingsView.theme; implicitHeight: 30
                            active: settingsView.shortcutProfile === "Edwin Default"
                            text: "Edwin Default"
                            onClicked: bridge.setShortcutProfile("Edwin Default")
                        }
                    }

                    ListView {
                        Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 4
                        model: settingsView.shortcutsList
                        delegate: RowLayout {
                            required property var modelData
                            width: ListView.view.width; height: 26
                            Text { Layout.preferredWidth: 190; text: modelData.label; color: settingsView.theme.textPrimary; font.pixelSize: 12 }
                            Text { Layout.fillWidth: true; text: modelData.description; color: settingsView.theme.textSecondary; font.pixelSize: 11; elide: Text.ElideRight }
                            Rectangle {
                                Layout.preferredWidth: 105; height: 22; radius: 6
                                color: settingsView.theme.interactiveGlass
                                border.width: 1; border.color: settingsView.theme.specularBorder
                                Text {
                                    anchors.centerIn: parent
                                    text: modelData.keySequence || "Unbound"
                                    color: settingsView.theme.accentColor
                                    font.family: "Consolas"; font.pixelSize: 11; font.bold: true
                                }
                            }
                        }
                    }
                }
            }

            GlassPanel {
                Layout.fillWidth: true; Layout.preferredHeight: 105
                theme: settingsView.theme; material: "secondary"
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 18; spacing: 6
                    Text { text: "Privacy & Security Architecture"; color: settingsView.theme.successColor; font.pixelSize: 14; font.bold: true }
                    Text {
                        Layout.fillWidth: true
                        text: "Offline-First • Zero Mandatory Accounts • Zero Telemetry • Sandboxed Document Decoder with Decompression-Bomb & Path-Traversal Protection."
                        color: settingsView.theme.textSecondary; font.pixelSize: 12; wrapMode: Text.Wrap
                    }
                }
            }
        }
    }
}
