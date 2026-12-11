import QtQuick
import QtQuick.Layouts
import "../components"

Item {
    id: homeView
    required property var theme
    required property var bridge
    signal playMediaRequested(string mediaUrl, string title)
    signal navigateRequested(string pageId)

    property var recentItems: []
    property string aiSummary: "Ask Edwin Intelligence anything: \"Show all FLAC files\", \"Find the movie I watched yesterday\", \"Play the audio embedded in this PDF\", or \"Convert this video to a smaller file\"."
    property var aiItems: []

    Component.onCompleted: {
        recentItems = bridge.getRecentlyPlayed()
    }

    Connections {
        target: bridge
        function onLibraryChanged() {
            homeView.recentItems = bridge.getRecentlyPlayed()
        }
        function onIntelligenceResult(res) {
            homeView.aiSummary = res.summary || ""
            homeView.aiItems = res.items || []
            if (res.action === "navigate" && res.actionPayload && res.actionPayload.view) {
                homeView.navigateRequested(res.actionPayload.view)
            }
        }
    }

    Flickable {
        anchors.fill: parent
        contentHeight: mainCol.implicitHeight + 24
        clip: true

        ColumnLayout {
            id: mainCol
            width: parent.width
            spacing: 18

            // Hero Liquid Glass Banner
            GlassPanel {
                Layout.fillWidth: true
                Layout.preferredHeight: 158
                theme: homeView.theme
                material: "highlight"
                luminousBorder: true

                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 24
                    spacing: 20

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        Text {
                            text: "EDWIN MEDIA PLAYER 2.0"
                            color: homeView.theme.accentColor
                            font.pixelSize: 11
                            font.bold: true
                            font.letterSpacing: 2.0
                        }
                        Text {
                            text: "Beyond Playback. Beyond Formats. Beyond Expectations."
                            color: homeView.theme.textPrimary
                            font.pixelSize: 22
                            font.bold: true
                        }
                        Text {
                            text: "4K/8K HDR • VLC Parity • Document Media Decoder • EAI • EGI • Discovery & Enhancement Studio"
                            color: homeView.theme.textSecondary
                            font.pixelSize: 12
                        }
                    }

                    RowLayout {
                        spacing: 10
                        GlassButton {
                            theme: homeView.theme
                            primary: true
                            text: "Document Decoder"
                            iconText: "◈"
                            onClicked: homeView.navigateRequested("document_decoder")
                        }
                        GlassButton {
                            theme: homeView.theme
                            text: "Open Stream"
                            iconText: "◎"
                            onClicked: homeView.navigateRequested("network")
                        }
                    }
                }
            }

            // Edwin Intelligence Assistant Card
            GlassPanel {
                Layout.fillWidth: true
                Layout.preferredHeight: 165
                theme: homeView.theme
                material: "primary"

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 18
                    spacing: 10

                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: "✦ Edwin Intelligence (Offline)"
                            color: homeView.theme.accentColor
                            font.pixelSize: 14
                            font.bold: true
                        }
                        Item { Layout.fillWidth: true }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Rectangle {
                            Layout.fillWidth: true
                            height: 38
                            radius: 12
                            color: homeView.theme.interactiveGlass
                            border.width: 1
                            border.color: aiInput.activeFocus ? homeView.theme.accentColor : homeView.theme.specularBorder
                            TextInput {
                                id: aiInput
                                anchors.fill: parent
                                anchors.margins: 10
                                color: homeView.theme.textPrimary
                                font.pixelSize: 13
                                verticalAlignment: TextInput.AlignVCenter
                                onAccepted: bridge.askIntelligence(text)
                                Text {
                                    visible: !aiInput.text
                                    text: "Ask Edwin Intelligence..."
                                    color: homeView.theme.textMuted
                                    font.pixelSize: 13
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                            }
                        }
                        GlassButton {
                            theme: homeView.theme
                            primary: true
                            text: "Ask"
                            onClicked: bridge.askIntelligence(aiInput.text)
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        text: homeView.aiSummary
                        color: homeView.theme.textSecondary
                        font.pixelSize: 12
                        wrapMode: Text.Wrap
                    }
                }
            }

            // Recently Played Section
            Text {
                text: "Continue Watching & Recently Played"
                color: homeView.theme.textPrimary
                font.pixelSize: 16
                font.bold: true
            }

            GlassPanel {
                Layout.fillWidth: true
                Layout.preferredHeight: 190
                theme: homeView.theme
                material: "secondary"

                Text {
                    visible: homeView.recentItems.length === 0
                    anchors.centerIn: parent
                    text: "No playback history yet. Open a media file, stream, or scan a library folder."
                    color: homeView.theme.textMuted
                    font.pixelSize: 13
                }

                ListView {
                    visible: homeView.recentItems.length > 0
                    anchors.fill: parent
                    anchors.margins: 14
                    orientation: ListView.Horizontal
                    spacing: 12
                    model: homeView.recentItems
                    clip: true

                    delegate: GlassPanel {
                        required property var modelData
                        width: 210
                        height: 158
                        theme: homeView.theme
                        material: "interactive"
                        cornerRadius: 14

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: 12
                            spacing: 6
                            Text {
                                text: modelData.mediaType === "audio" ? "♫ AUDIO" : "▶ VIDEO"
                                color: homeView.theme.accentColor
                                font.pixelSize: 10
                                font.bold: true
                            }
                            Text {
                                Layout.fillWidth: true
                                text: modelData.title
                                color: homeView.theme.textPrimary
                                font.pixelSize: 13
                                font.bold: true
                                elide: Text.ElideRight
                                maximumLineCount: 2
                                wrapMode: Text.Wrap
                            }
                            Text {
                                text: modelData.codec + " • " + (modelData.resolution || modelData.extension.toUpperCase())
                                color: homeView.theme.textSecondary
                                font.pixelSize: 11
                            }
                            Item { Layout.fillHeight: true }
                            GlassButton {
                                Layout.fillWidth: true
                                implicitHeight: 30
                                theme: homeView.theme
                                text: "Resume"
                                onClicked: homeView.playMediaRequested(modelData.url, modelData.title)
                            }
                        }
                    }
                }
            }
        }
    }
}
