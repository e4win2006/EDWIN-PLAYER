import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs
import "../components"

Item {
    id: discView
    property var theme: null
    required property var bridge
    signal playMediaRequested(string mediaUrl, string title)

    property string discSummary: "Try: \"Find all Malayalam movies\", \"Show movies I haven't finished\", \"Find videos with DTS audio\", or \"Find files containing embedded subtitles\"."
    property var discItems: []
    property var scenesList: []
    property string syncStatus: "Local-only by default. Export/Import a signed continuity bundle or start EMP Media Server."
    property bool serverRunning: false
    property string serverUrl: ""
    property string serverToken: ""

    FileDialog {
        id: sceneFileDialog
        title: "Select Video for Opt-In Scene Analysis"
        onAccepted: bridge.analyzeVideoScenesAsync(selectedFile.toString())
    }

    FolderDialog {
        id: exportSyncDialog
        title: "Export Continuity Sync Bundle"
        onAccepted: {
            var out = bridge.exportContinuityBundle(selectedFolder.toString())
            discView.syncStatus = "Exported continuity bundle: " + out
        }
    }

    FileDialog {
        id: importSyncDialog
        title: "Import Continuity Sync Bundle"
        nameFilters: ["JSON (*.json)"]
        onAccepted: {
            discView.syncStatus = bridge.importContinuityBundle(selectedFile.toString())
        }
    }

    Connections {
        target: bridge
        function onDiscoveryResult(res) {
            discView.discSummary = res.summary || ""
            discView.discItems = res.items || []
        }
        function onSceneAnalysisFinished(list) {
            discView.scenesList = list || []
        }
        function onMediaServerChanged(running, url, token) {
            discView.serverRunning = running
            discView.serverUrl = url
            discView.serverToken = token
        }
    }

    Flickable {
        anchors.fill: parent
        contentHeight: col.implicitHeight + 24
        clip: true

        ColumnLayout {
            id: col
            width: parent.width
            spacing: 14

            Text {
                text: "✦ Edwin Media Discovery, Scene Intelligence & Ecosystem"
                color: discView.theme.textPrimary
                font.pixelSize: 20; font.bold: true
            }

            // 1. Media Discovery
            GlassPanel {
                Layout.fillWidth: true; Layout.preferredHeight: 220
                theme: discView.theme; material: "primary"; luminousBorder: true
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 16; spacing: 8
                    Text { text: "Intelligent Media Discovery (Offline)"; color: discView.theme.accentColor; font.pixelSize: 13; font.bold: true }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 10
                        Rectangle {
                            Layout.fillWidth: true; height: 36; radius: 10
                            color: discView.theme.interactiveGlass
                            border.width: 1; border.color: discView.theme.specularBorder
                            TextInput {
                                id: discInput
                                anchors.fill: parent; anchors.margins: 9
                                color: discView.theme.textPrimary; font.pixelSize: 12
                                onAccepted: bridge.runMediaDiscovery(text)
                                Text { visible: !discInput.text; text: "Find videos with DTS audio, embedded subtitles, unfinished movies..."; color: discView.theme.textMuted; font.pixelSize: 12 }
                            }
                        }
                        GlassButton { theme: discView.theme; primary: true; text: "Discover"; onClicked: bridge.runMediaDiscovery(discInput.text) }
                    }
                    Text { text: discView.discSummary; color: discView.theme.textSecondary; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true }
                    ListView {
                        Layout.fillWidth: true; Layout.fillHeight: true; orientation: ListView.Horizontal; spacing: 8; clip: true
                        model: discView.discItems
                        delegate: GlassButton {
                            required property var modelData
                            theme: discView.theme
                            text: "▶ " + modelData.title
                            onClicked: discView.playMediaRequested(modelData.url, modelData.title)
                        }
                    }
                }
            }

            // 2. Scene Intelligence (Opt-in)
            GlassPanel {
                Layout.fillWidth: true; Layout.preferredHeight: 200
                theme: discView.theme; material: "secondary"
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 16; spacing: 8
                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Scene Intelligence (Opt-In FFmpeg Analysis)"; color: discView.theme.accentColor; font.pixelSize: 13; font.bold: true }
                        Item { Layout.fillWidth: true }
                        GlassButton { theme: discView.theme; text: "Analyze Video Scenes..."; onClicked: sceneFileDialog.open() }
                    }
                    Text {
                        visible: discView.scenesList.length === 0
                        text: "No scenes indexed yet. EMP never analyzes videos in the background without your permission."
                        color: discView.theme.textMuted; font.pixelSize: 12
                    }
                    ListView {
                        visible: discView.scenesList.length > 0
                        Layout.fillWidth: true; Layout.fillHeight: true; orientation: ListView.Horizontal; spacing: 10; clip: true
                        model: discView.scenesList
                        delegate: GlassPanel {
                            required property var modelData
                            width: 150; height: 118
                            theme: discView.theme; material: "interactive"; cornerRadius: 10
                            ColumnLayout {
                                anchors.fill: parent; anchors.margins: 6; spacing: 4
                                Image {
                                    Layout.fillWidth: true; Layout.fillHeight: true
                                    source: modelData.thumbnailUrl
                                    fillMode: Image.PreserveAspectCrop
                                }
                                Text { text: modelData.label; color: discView.theme.textPrimary; font.pixelSize: 10; elide: Text.ElideRight; Layout.fillWidth: true }
                            }
                            MouseArea {
                                anchors.fill: parent
                                onClicked: discView.playMediaRequested(modelData.videoUrl, modelData.label)
                            }
                        }
                    }
                }
            }

            // 3. Continuity & EMP Media Server
            GlassPanel {
                Layout.fillWidth: true; Layout.preferredHeight: 165
                theme: discView.theme; material: "primary"
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 16; spacing: 8
                    Text { text: "Cross-Device Continuity & EMP Media Server"; color: discView.theme.accentColor; font.pixelSize: 13; font.bold: true }
                    RowLayout {
                        spacing: 10
                        GlassButton { theme: discView.theme; text: "Export Sync Bundle"; onClicked: exportSyncDialog.open() }
                        GlassButton { theme: discView.theme; text: "Import Sync Bundle"; onClicked: importSyncDialog.open() }
                        GlassButton {
                            theme: discView.theme
                            primary: discView.serverRunning
                            text: discView.serverRunning ? "Stop Media Server" : "Start EMP Media Server"
                            onClicked: bridge.toggleMediaServer(!discView.serverRunning)
                        }
                    }
                    Text { text: discView.syncStatus; color: discView.theme.textSecondary; font.pixelSize: 11; wrapMode: Text.Wrap; Layout.fillWidth: true }
                    Text {
                        visible: discView.serverRunning
                        text: "Server URL: " + discView.serverUrl + "/api/library?token=" + discView.serverToken
                        color: discView.theme.successColor; font.family: "Consolas"; font.pixelSize: 11; elide: Text.ElideRight; Layout.fillWidth: true
                    }
                }
            }
        }
    }
}
