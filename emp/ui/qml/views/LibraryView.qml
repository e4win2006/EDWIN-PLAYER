import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs
import "../components"

Item {
    id: libView
    required property var theme
    required property var bridge
    property string filterType: ""   // "", "audio", "video"
    property string heading: "Media Library"
    signal playMediaRequested(string mediaUrl, string title)

    property var items: []
    property string searchQuery: ""
    property bool favoritesOnly: false

    function refresh() {
        items = bridge.getLibraryItems(filterType, searchQuery, favoritesOnly)
    }

    onFilterTypeChanged: refresh()
    Component.onCompleted: refresh()

    Connections {
        target: bridge
        function onLibraryChanged() { libView.refresh() }
    }

    FolderDialog {
        id: folderDialog
        title: "Select Media Folder to Scan"
        onAccepted: {
            bridge.scanFolder(selectedFolder.toString())
            libView.refresh()
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            Text {
                text: libView.heading + " (" + libView.items.length + ")"
                color: libView.theme.textPrimary
                font.pixelSize: 20
                font.bold: true
            }

            Item { Layout.fillWidth: true }

            Rectangle {
                Layout.preferredWidth: 220
                height: 36
                radius: 12
                color: libView.theme.interactiveGlass
                border.width: 1
                border.color: libView.theme.specularBorder
                TextInput {
                    id: libSearch
                    anchors.fill: parent
                    anchors.margins: 9
                    color: libView.theme.textPrimary
                    font.pixelSize: 12
                    verticalAlignment: TextInput.AlignVCenter
                    onTextChanged: {
                        libView.searchQuery = text
                        libView.refresh()
                    }
                    Text {
                        visible: !libSearch.text
                        text: "Filter media..."
                        color: libView.theme.textMuted
                        font.pixelSize: 12
                        anchors.verticalCenter: parent.verticalCenter
                    }
                }
            }

            GlassButton {
                theme: libView.theme
                active: libView.favoritesOnly
                text: "★ Favorites"
                onClicked: {
                    libView.favoritesOnly = !libView.favoritesOnly
                    libView.refresh()
                }
            }

            GlassButton {
                theme: libView.theme
                primary: true
                iconText: "+"
                text: "Scan Folder"
                onClicked: folderDialog.open()
            }
        }

        GlassPanel {
            Layout.fillWidth: true
            Layout.fillHeight: true
            theme: libView.theme
            material: "secondary"

            Text {
                visible: libView.items.length === 0
                anchors.centerIn: parent
                text: "No media items found. Click '+ Scan Folder' to index your music or videos."
                color: libView.theme.textMuted
                font.pixelSize: 13
            }

            ListView {
                visible: libView.items.length > 0
                anchors.fill: parent
                anchors.margins: 12
                spacing: 8
                clip: true
                model: libView.items

                delegate: GlassPanel {
                    required property var modelData
                    width: ListView.view.width
                    height: 60
                    theme: libView.theme
                    material: "interactive"
                    cornerRadius: 12

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 14
                        anchors.rightMargin: 14
                        spacing: 12

                        Text {
                            text: modelData.mediaType === "audio" ? "♫" : "▶"
                            color: libView.theme.accentColor
                            font.pixelSize: 16
                        }

                        Column {
                            Layout.fillWidth: true
                            Text {
                                width: parent.width
                                text: modelData.title
                                color: libView.theme.textPrimary
                                font.pixelSize: 13
                                font.weight: Font.DemiBold
                                elide: Text.ElideRight
                            }
                            Text {
                                width: parent.width
                                text: modelData.extension.toUpperCase() + " • " + Math.round(modelData.sizeBytes / 1024) + " KB" + (modelData.artist ? (" • " + modelData.artist) : "")
                                color: libView.theme.textSecondary
                                font.pixelSize: 11
                                elide: Text.ElideRight
                            }
                        }

                        GlassButton {
                            theme: libView.theme
                            implicitWidth: 36; implicitHeight: 32
                            text: modelData.isFavorite ? "★" : "☆"
                            active: modelData.isFavorite
                            onClicked: bridge.toggleFavorite(modelData.id)
                        }

                        GlassButton {
                            theme: libView.theme
                            primary: true
                            implicitWidth: 74; implicitHeight: 32
                            text: "Play"
                            onClicked: libView.playMediaRequested(modelData.url, modelData.title)
                        }
                    }
                }
            }
        }
    }
}
