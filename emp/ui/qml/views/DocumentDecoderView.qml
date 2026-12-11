import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs
import "../components"

Item {
    id: docView
    required property var theme
    required property var bridge
    signal playDecodedMedia(string mediaUrl, string title)

    property string selectedDocPath: ""
    property string textPreview: "Open a TXT, PDF, HTML, XML, JSON, Markdown, or CSV file containing encoded media (e.g. music.mp3.encoded.txt or movie.mp4.encoded.pdf)."
    property var candidates: []
    property int selectedCandidateIdx: 0
    property int progressPct: 0
    property string progressMsg: "Ready"
    property string decodedMediaUrl: ""
    property string decodedFormat: ""
    property bool needsPassword: false
    property string statusNote: ""

    FileDialog {
        id: docDialog
        title: "Open Document for Media Decoding"
        nameFilters: ["Documents (*.txt *.pdf *.html *.xml *.json *.md *.csv)", "All files (*)"]
        onAccepted: {
            docView.selectedDocPath = selectedFile.toString()
            docView.decodedMediaUrl = ""
            docView.needsPassword = false
            docView.statusNote = ""
            bridge.inspectDocumentAsync(docView.selectedDocPath)
        }
    }

    FolderDialog {
        id: exportFolderDialog
        title: "Select Export Folder"
        onAccepted: {
            var out = bridge.exportLastDecoded(selectedFolder.toString(), "emp_decoded_media")
            if (out) docView.statusNote = "Exported safely to: " + out
        }
    }

    Connections {
        target: bridge
        function onDocDecodeProgress(pct, msg) {
            docView.progressPct = pct
            docView.progressMsg = msg
        }
        function onDocScanFinished(report) {
            docView.textPreview = report.textPreview || "(No readable text preview)"
            docView.candidates = report.candidates || []
            docView.selectedCandidateIdx = 0
            if (report.error) docView.statusNote = "Error: " + report.error
            else if (docView.candidates.length === 0) docView.statusNote = "No playable encoded media signatures detected in this document."
            else docView.statusNote = "Detected " + docView.candidates.length + " encoded media payload(s)."
        }
        function onDocDecodeFinished(res) {
            if (res.success) {
                docView.decodedMediaUrl = res.mediaUrl
                docView.decodedFormat = res.formatName + " (" + Math.round(res.outputBytes / 1024) + " KB)"
                docView.needsPassword = false
                docView.statusNote = "Validated & ready: " + docView.decodedFormat
            } else {
                docView.needsPassword = !!res.needsPassword
                docView.statusNote = res.error || "Decoding failed."
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            Text {
                text: "◈ Document Media Decoder"
                color: docView.theme.textPrimary
                font.pixelSize: 20
                font.bold: true
            }
            Item { Layout.fillWidth: true }
            GlassButton {
                theme: docView.theme
                primary: true
                text: "Open TXT / PDF / Doc"
                onClicked: docDialog.open()
            }
        }

        // Animated Progress Strip
        GlassPanel {
            Layout.fillWidth: true
            Layout.preferredHeight: 54
            theme: docView.theme
            material: "highlight"

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 12
                spacing: 4
                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: docView.progressMsg
                        color: docView.theme.textPrimary
                        font.pixelSize: 12
                        font.weight: Font.Medium
                    }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: docView.progressPct + "%"
                        color: docView.theme.accentColor
                        font.pixelSize: 12
                        font.bold: true
                    }
                }
                Rectangle {
                    Layout.fillWidth: true
                    height: 4; radius: 2
                    color: "#22FFFFFF"
                    Rectangle {
                        width: parent.width * (docView.progressPct / 100.0)
                        height: parent.height; radius: 2
                        color: docView.theme.accentColor
                        Behavior on width { NumberAnimation { duration: docView.theme.animFast } }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 14

            // Left: Document Preview
            GlassPanel {
                Layout.fillWidth: true
                Layout.fillHeight: true
                theme: docView.theme
                material: "secondary"

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 8
                    Text {
                        text: "Document Preview (Sandboxed • No Script Execution)"
                        color: docView.theme.textSecondary
                        font.pixelSize: 12
                        font.bold: true
                    }
                    Flickable {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        contentHeight: previewTextItem.implicitHeight
                        clip: true
                        Text {
                            id: previewTextItem
                            width: parent.width
                            text: docView.textPreview
                            color: docView.theme.textPrimary
                            font.family: "Consolas"
                            font.pixelSize: 11
                            wrapMode: Text.WrapAnywhere
                        }
                    }
                }
            }

            // Right: Detected Payloads & Actions
            GlassPanel {
                Layout.fillWidth: true
                Layout.fillHeight: true
                theme: docView.theme
                material: "primary"
                luminousBorder: docView.candidates.length > 0

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 10

                    Text {
                        text: "Detected Media Payloads (" + docView.candidates.length + ")"
                        color: docView.theme.textPrimary
                        font.pixelSize: 14
                        font.bold: true
                    }

                    ListView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: 8
                        clip: true
                        model: docView.candidates

                        delegate: GlassPanel {
                            required property var modelData
                            required property int index
                            width: ListView.view.width
                            height: 82
                            theme: docView.theme
                            material: docView.selectedCandidateIdx === index ? "highlight" : "interactive"
                            cornerRadius: 12
                            luminousBorder: docView.selectedCandidateIdx === index

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 10
                                spacing: 4
                                RowLayout {
                                    Layout.fillWidth: true
                                    Text {
                                        text: modelData.formatName + " (" + modelData.confidence + "%)"
                                        color: docView.theme.accentColor
                                        font.pixelSize: 13
                                        font.bold: true
                                    }
                                    Item { Layout.fillWidth: true }
                                    Text {
                                        text: modelData.encoding
                                        color: docView.theme.textSecondary
                                        font.pixelSize: 11
                                    }
                                }
                                Text {
                                    text: "Source: " + modelData.location + " • ~" + Math.round(modelData.estimatedBytes / 1024) + " KB"
                                    color: docView.theme.textSecondary
                                    font.pixelSize: 11
                                }
                                Text {
                                    visible: modelData.requiresPassword
                                    text: "🔒 Password-protected container"
                                    color: docView.theme.warningColor
                                    font.pixelSize: 11
                                }
                            }

                            MouseArea {
                                anchors.fill: parent
                                onClicked: docView.selectedCandidateIdx = index
                            }
                        }
                    }

                    // Password Field (shown for encrypted containers)
                    Rectangle {
                        visible: docView.needsPassword || (docView.candidates.length > 0 && docView.candidates[docView.selectedCandidateIdx].requiresPassword)
                        Layout.fillWidth: true
                        height: 36; radius: 10
                        color: docView.theme.interactiveGlass
                        border.width: 1; border.color: docView.theme.warningColor
                        TextInput {
                            id: pwdInput
                            anchors.fill: parent; anchors.margins: 8
                            echoMode: TextInput.Password
                            color: docView.theme.textPrimary
                            font.pixelSize: 12
                            Text {
                                visible: !pwdInput.text
                                text: "Enter container password..."
                                color: docView.theme.textMuted
                                font.pixelSize: 12
                            }
                        }
                    }

                    Text {
                        visible: docView.statusNote.length > 0
                        Layout.fillWidth: true
                        text: docView.statusNote
                        color: docView.theme.textSecondary
                        font.pixelSize: 12
                        wrapMode: Text.Wrap
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        GlassButton {
                            Layout.fillWidth: true
                            theme: docView.theme
                            primary: true
                            text: "Decode & Validate"
                            onClicked: bridge.decodeDocumentCandidateAsync(docView.selectedCandidateIdx, pwdInput.text)
                        }
                        GlassButton {
                            visible: docView.decodedMediaUrl.length > 0
                            theme: docView.theme
                            active: true
                            text: "▶ Play Now"
                            onClicked: docView.playDecodedMedia(docView.decodedMediaUrl, "Decoded: " + docView.decodedFormat)
                        }
                        GlassButton {
                            visible: docView.decodedMediaUrl.length > 0
                            theme: docView.theme
                            text: "Export"
                            onClicked: exportFolderDialog.open()
                        }
                    }
                }
            }
        }
    }
}
