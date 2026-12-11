import QtQuick
import QtQuick.Layouts
import "../components"

Item {
    id: netView
    required property var theme
    required property var bridge
    signal playStreamRequested(string streamUrl, string title)

    property string diagResult: "Enter an HTTP/HTTPS, HLS (.m3u8), MPEG-DASH (.mpd), RTSP, RTP, UDP, or SMB stream URL."
    property bool canPlay: false

    Connections {
        target: bridge
        function onStreamDiagnosed(d) {
            if (d.reachable) {
                netView.canPlay = true
                netView.diagResult = "Protocol: " + d.protocol + " | Host: " + d.host + ":" + d.port +
                    " | Latency: " + d.latencyMs + " ms" +
                    (d.resolution ? (" | Stream: " + d.resolution) : "")
            } else {
                netView.canPlay = false
                netView.diagResult = "Diagnostics failed: " + (d.error || "Host unreachable")
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 16

        Text {
            text: "◎ Network & Live Streams"
            color: netView.theme.textPrimary
            font.pixelSize: 20; font.bold: true
        }

        GlassPanel {
            Layout.fillWidth: true
            Layout.preferredHeight: 210
            theme: netView.theme
            material: "primary"
            luminousBorder: true

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 20
                spacing: 12

                Text {
                    text: "Stream URL (HTTP, HTTPS, HLS, DASH, RTSP, RTP, UDP, SMB)"
                    color: netView.theme.textSecondary
                    font.pixelSize: 12; font.bold: true
                }

                Rectangle {
                    Layout.fillWidth: true; height: 42; radius: 12
                    color: netView.theme.interactiveGlass
                    border.width: 1; border.color: urlInput.activeFocus ? netView.theme.accentColor : netView.theme.specularBorder
                    TextInput {
                        id: urlInput
                        anchors.fill: parent; anchors.margins: 11
                        color: netView.theme.textPrimary; font.pixelSize: 13
                        selectByMouse: true
                        Text {
                            visible: !urlInput.text
                            text: "https://example.com/live/stream.m3u8 or rtsp://camera-ip:554/stream"
                            color: netView.theme.textMuted; font.pixelSize: 12
                        }
                    }
                }

                RowLayout {
                    spacing: 10
                    GlassButton {
                        theme: netView.theme
                        text: "Run Diagnostics"
                        onClicked: bridge.diagnoseStreamAsync(urlInput.text)
                    }
                    GlassButton {
                        theme: netView.theme
                        primary: true
                        text: "▶ Play Stream"
                        onClicked: {
                            if (urlInput.text.trim().length > 0) {
                                netView.playStreamRequested(urlInput.text.trim(), urlInput.text.trim())
                            }
                        }
                    }
                }

                Text {
                    Layout.fillWidth: true
                    text: netView.diagResult
                    color: netView.canPlay ? netView.theme.successColor : netView.theme.textSecondary
                    font.pixelSize: 12
                    wrapMode: Text.Wrap
                }
            }
        }

        Item { Layout.fillHeight: true }
    }
}
