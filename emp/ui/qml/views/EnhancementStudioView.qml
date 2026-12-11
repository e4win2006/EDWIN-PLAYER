import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import QtQuick.Dialogs
import "../components"

Item {
    id: enhView
    property var theme: null
    required property var bridge

    property string selectedMedia: ""
    property string origImgUrl: ""
    property string enhImgUrl: ""
    property string audioReport: "Select a media file to analyze its audio profile (Speech, Cinema Surround, Music) & loudness."

    FileDialog {
        id: enhFileDialog
        title: "Select Media for Enhancement & Audio Analysis"
        onAccepted: enhView.selectedMedia = selectedFile.toString()
    }

    Connections {
        target: bridge
        function onEnhancementComparisonReady(origUrl, enhUrl) {
            enhView.origImgUrl = origUrl
            enhView.enhImgUrl = enhUrl
        }
        function onAudioAnalysisFinished(rep) {
            enhView.audioReport = rep.summary || ""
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

            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: "◈ Video Enhancement Studio & Audio Intelligence"
                    color: enhView.theme.textPrimary
                    font.pixelSize: 20; font.bold: true
                }
                Item { Layout.fillWidth: true }
                GlassButton { theme: enhView.theme; primary: true; text: "Select Media"; onClicked: enhFileDialog.open() }
            }

            // Video Filter Controls + Original vs Enhanced Preview
            GlassPanel {
                Layout.fillWidth: true; Layout.preferredHeight: 330
                theme: enhView.theme; material: "primary"; luminousBorder: true
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 16; spacing: 10
                    RowLayout {
                        spacing: 16
                        CheckBox { id: cbDenoise; text: "Denoise (hqdn3d)" }
                        CheckBox { id: cbSharpen; text: "Sharpen (unsharp)"; checked: true }
                        CheckBox { id: cbTone; text: "HDR Tone Map" }
                        Item { Layout.fillWidth: true }
                        GlassButton {
                            theme: enhView.theme; primary: true; text: "Compare Original vs Enhanced"
                            onClicked: {
                                if (enhView.selectedMedia) {
                                    bridge.previewVideoEnhancementAsync(
                                        enhView.selectedMedia, cbDenoise.checked, cbSharpen.checked, cbTone.checked,
                                        slBright.value, slContrast.value
                                    )
                                }
                            }
                        }
                    }

                    RowLayout {
                        spacing: 16
                        Text { text: "Brightness"; color: enhView.theme.textSecondary; font.pixelSize: 12 }
                        Slider { id: slBright; from: -0.3; to: 0.3; value: 0.0; Layout.preferredWidth: 140 }
                        Text { text: "Contrast"; color: enhView.theme.textSecondary; font.pixelSize: 12 }
                        Slider { id: slContrast; from: 0.6; to: 1.6; value: 1.05; Layout.preferredWidth: 140 }
                    }

                    RowLayout {
                        Layout.fillWidth: true; Layout.fillHeight: true; spacing: 12
                        GlassPanel {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            theme: enhView.theme; material: "secondary"
                            Image { anchors.fill: parent; anchors.margins: 6; source: enhView.origImgUrl; fillMode: Image.PreserveAspectFit }
                            Text { anchors.top: parent.top; anchors.left: parent.left; anchors.margins: 10; text: "ORIGINAL"; color: "#FFFFFF"; font.pixelSize: 10; font.bold: true }
                        }
                        GlassPanel {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            theme: enhView.theme; material: "secondary"
                            Image { anchors.fill: parent; anchors.margins: 6; source: enhView.enhImgUrl; fillMode: Image.PreserveAspectFit }
                            Text { anchors.top: parent.top; anchors.left: parent.left; anchors.margins: 10; text: "ENHANCED"; color: enhView.theme.accentColor; font.pixelSize: 10; font.bold: true }
                        }
                    }
                }
            }

            // Advanced Audio Intelligence
            GlassPanel {
                Layout.fillWidth: true; Layout.preferredHeight: 130
                theme: enhView.theme; material: "secondary"
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 16; spacing: 8
                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Advanced Audio Intelligence"; color: enhView.theme.accentColor; font.pixelSize: 13; font.bold: true }
                        Item { Layout.fillWidth: true }
                        GlassButton {
                            theme: enhView.theme; text: "Analyze Audio Profile"
                            onClicked: { if (enhView.selectedMedia) bridge.analyzeAudioProfileAsync(enhView.selectedMedia) }
                        }
                    }
                    Text { Layout.fillWidth: true; text: enhView.audioReport; color: enhView.theme.textPrimary; font.pixelSize: 12; wrapMode: Text.Wrap }
                }
            }
        }
    }
}
