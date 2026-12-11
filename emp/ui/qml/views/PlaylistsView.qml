import QtQuick
import QtQuick.Layouts
import "../components"

Item {
    id: plView
    required property var theme
    required property var bridge
    signal playMediaRequested(string mediaUrl, string title)

    property var playlists: []
    property var selectedItems: []
    property string selectedName: ""

    function refresh() {
        playlists = bridge.getPlaylists()
    }

    Component.onCompleted: refresh()
    Connections {
        target: bridge
        function onPlaylistsChanged() { plView.refresh() }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            Text {
                text: "☰ Playlists"
                color: plView.theme.textPrimary
                font.pixelSize: 20; font.bold: true
            }
            Item { Layout.fillWidth: true }
            Rectangle {
                Layout.preferredWidth: 200; height: 36; radius: 12
                color: plView.theme.interactiveGlass
                border.width: 1; border.color: plView.theme.specularBorder
                TextInput {
                    id: plNameInput
                    anchors.fill: parent; anchors.margins: 9
                    color: plView.theme.textPrimary; font.pixelSize: 12
                    Text { visible: !plNameInput.text; text: "New playlist name..."; color: plView.theme.textMuted; font.pixelSize: 12 }
                }
            }
            GlassButton {
                theme: plView.theme; primary: true; text: "Create"
                onClicked: {
                    if (plNameInput.text.trim().length > 0) {
                        bridge.createPlaylist(plNameInput.text.trim())
                        plNameInput.text = ""
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 14

            GlassPanel {
                Layout.preferredWidth: 260; Layout.fillHeight: true
                theme: plView.theme; material: "secondary"
                ListView {
                    anchors.fill: parent; anchors.margins: 10; spacing: 6; clip: true
                    model: plView.playlists
                    delegate: GlassPanel {
                        required property var modelData
                        width: ListView.view.width; height: 50
                        theme: plView.theme; material: "interactive"; cornerRadius: 12
                        RowLayout {
                            anchors.fill: parent; anchors.margins: 12
                            Text { Layout.fillWidth: true; text: modelData.name; color: plView.theme.textPrimary; font.pixelSize: 13; font.bold: true }
                            Text { text: modelData.item_count + " items"; color: plView.theme.textSecondary; font.pixelSize: 11 }
                        }
                        MouseArea {
                            anchors.fill: parent
                            onClicked: {
                                plView.selectedName = modelData.name
                                plView.selectedItems = bridge.getPlaylistItems(modelData.id)
                            }
                        }
                    }
                }
            }

            GlassPanel {
                Layout.fillWidth: true; Layout.fillHeight: true
                theme: plView.theme; material: "primary"
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 16; spacing: 8
                    Text {
                        text: plView.selectedName ? ("Playlist: " + plView.selectedName) : "Select a playlist"
                        color: plView.theme.textPrimary; font.pixelSize: 15; font.bold: true
                    }
                    ListView {
                        Layout.fillWidth: true; Layout.fillHeight: true; spacing: 6; clip: true
                        model: plView.selectedItems
                        delegate: GlassPanel {
                            required property var modelData
                            width: ListView.view.width; height: 48
                            theme: plView.theme; material: "interactive"; cornerRadius: 10
                            RowLayout {
                                anchors.fill: parent; anchors.margins: 10
                                Text { Layout.fillWidth: true; text: modelData.title; color: plView.theme.textPrimary; font.pixelSize: 12 }
                                GlassButton {
                                    theme: plView.theme; primary: true; implicitWidth: 68; implicitHeight: 28; text: "Play"
                                    onClicked: plView.playMediaRequested(modelData.url, modelData.title)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
