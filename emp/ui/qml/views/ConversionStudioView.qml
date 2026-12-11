import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs
import "../components"

Item {
    id: studioView
    required property var theme
    required property var bridge

    property var profiles: []
    property string selectedProfileId: "mobile_mp4"
    property string inputFile: ""
    property string outputDir: ""
    property int estimatedBytes: 0
    property int convPct: 0
    property string convStatus: "Select an input media file, target profile, and output folder."

    Component.onCompleted: profiles = bridge.getConversionProfiles()

    FileDialog {
        id: inFileDialog
        title: "Select Source Media File"
        onAccepted: {
            studioView.inputFile = selectedFile.toString()
            studioView.estimatedBytes = bridge.estimateConversionSizeBytes(studioView.inputFile, studioView.selectedProfileId)
        }
    }

    FolderDialog {
        id: outDirDialog
        title: "Select Output Directory"
        onAccepted: studioView.outputDir = selectedFolder.toString()
    }

    Connections {
        target: bridge
        function onConversionProgress(pct, msg) {
            studioView.convPct = pct
            studioView.convStatus = msg
        }
        function onConversionFinished(ok, outPath, msg) {
            studioView.convStatus = ok ? ("Done: " + outPath) : ("Error: " + msg)
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 14

        Text {
            text: "⚙ Media Conversion & Processing Studio (FFmpeg)"
            color: studioView.theme.textPrimary
            font.pixelSize: 20; font.bold: true
        }

        GlassPanel {
            Layout.fillWidth: true
            Layout.preferredHeight: 110
            theme: studioView.theme
            material: "secondary"

            ColumnLayout {
                anchors.fill: parent; anchors.margins: 16; spacing: 10
                RowLayout {
                    Layout.fillWidth: true; spacing: 10
                    GlassButton { theme: studioView.theme; text: "Select Input Media"; onClicked: inFileDialog.open() }
                    Text { Layout.fillWidth: true; text: studioView.inputFile || "No input file selected"; color: studioView.theme.textSecondary; font.pixelSize: 12; elide: Text.ElideMiddle }
                }
                RowLayout {
                    Layout.fillWidth: true; spacing: 10
                    GlassButton { theme: studioView.theme; text: "Select Output Folder"; onClicked: outDirDialog.open() }
                    Text { Layout.fillWidth: true; text: studioView.outputDir || "No output folder selected"; color: studioView.theme.textSecondary; font.pixelSize: 12; elide: Text.ElideMiddle }
                }
            }
        }

        GridView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            cellWidth: 260; cellHeight: 96
            clip: true
            model: studioView.profiles

            delegate: Item {
                required property var modelData
                width: 252; height: 88
                GlassPanel {
                    anchors.fill: parent
                    theme: studioView.theme
                    material: studioView.selectedProfileId === modelData.id ? "highlight" : "interactive"
                    luminousBorder: studioView.selectedProfileId === modelData.id
                    cornerRadius: 14

                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 12; spacing: 4
                        Text { text: modelData.name; color: studioView.theme.textPrimary; font.pixelSize: 13; font.bold: true }
                        Text { Layout.fillWidth: true; text: modelData.description; color: studioView.theme.textSecondary; font.pixelSize: 11; wrapMode: Text.Wrap }
                    }
                    MouseArea {
                        anchors.fill: parent
                        onClicked: {
                            studioView.selectedProfileId = modelData.id
                            if (studioView.inputFile) {
                                studioView.estimatedBytes = bridge.estimateConversionSizeBytes(studioView.inputFile, modelData.id)
                            }
                        }
                    }
                }
            }
        }

        GlassPanel {
            Layout.fillWidth: true
            Layout.preferredHeight: 82
            theme: studioView.theme
            material: "primary"

            RowLayout {
                anchors.fill: parent; anchors.margins: 16; spacing: 16
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 4
                    Text {
                        text: studioView.convStatus + (studioView.estimatedBytes > 0 ? (" • Est. Size: ~" + (studioView.estimatedBytes / (1024 * 1024)).toFixed(2) + " MB") : "")
                        color: studioView.theme.textPrimary; font.pixelSize: 12
                    }
                    Rectangle {
                        Layout.fillWidth: true; height: 5; radius: 3; color: "#22FFFFFF"
                        Rectangle {
                            width: parent.width * (studioView.convPct / 100.0)
                            height: parent.height; radius: 3; color: studioView.theme.accentColor
                        }
                    }
                }
                GlassButton {
                    theme: studioView.theme; primary: true; text: "Start Conversion"
                    onClicked: {
                        if (studioView.inputFile && studioView.outputDir) {
                            bridge.startConversionAsync(studioView.inputFile, studioView.outputDir, studioView.selectedProfileId)
                        }
                    }
                }
            }
        }
    }
}
