import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import "../components"

Item {
    id: eqView
    required property var theme
    required property var bridge

    property var presets: []
    property var freqs: []
    property var bands: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    property string ffmpegFilter: "anull"

    function syncFromBridge() {
        presets = bridge.getEqPresets()
        freqs = bridge.getEqFrequencies()
        bands = bridge.getEqBands()
        ffmpegFilter = bridge.getCurrentFfmpegAudioFilter()
    }

    Component.onCompleted: syncFromBridge()
    Connections {
        target: bridge
        function onEqChanged() { eqView.syncFromBridge() }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 16

        Text {
            text: "ılı 10-Band Professional Equalizer & Audio DSP"
            color: eqView.theme.textPrimary
            font.pixelSize: 20; font.bold: true
        }

        // Presets Row
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Repeater {
                model: eqView.presets
                delegate: GlassButton {
                    required property string modelData
                    theme: eqView.theme
                    text: modelData
                    onClicked: bridge.applyEqPreset(modelData)
                }
            }
        }

        // 10-Band Sliders
        GlassPanel {
            Layout.fillWidth: true
            Layout.fillHeight: true
            theme: eqView.theme
            material: "primary"
            luminousBorder: true

            RowLayout {
                anchors.fill: parent
                anchors.margins: 24
                spacing: 12

                Repeater {
                    model: 10
                    delegate: ColumnLayout {
                        required property int index
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: 8

                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            text: (eqView.bands[index] >= 0 ? "+" : "") + eqView.bands[index].toFixed(1) + " dB"
                            color: eqView.theme.accentColor
                            font.pixelSize: 11
                        }

                        Slider {
                            Layout.alignment: Qt.AlignHCenter
                            Layout.fillHeight: true
                            orientation: Qt.Vertical
                            from: -12.0; to: 12.0
                            value: eqView.bands[index]
                            onMoved: bridge.setEqBand(index, value)
                        }

                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            text: eqView.freqs[index] >= 1000 ? ((eqView.freqs[index] / 1000) + "k") : (eqView.freqs[index] + "Hz")
                            color: eqView.theme.textSecondary
                            font.pixelSize: 11
                        }
                    }
                }
            }
        }

        GlassPanel {
            Layout.fillWidth: true
            Layout.preferredHeight: 54
            theme: eqView.theme
            material: "secondary"
            Text {
                anchors.fill: parent; anchors.margins: 14
                verticalAlignment: Text.AlignVCenter
                text: "FFmpeg DSP Graph: " + eqView.ffmpegFilter
                color: eqView.theme.textSecondary
                font.family: "Consolas"; font.pixelSize: 11
                elide: Text.ElideRight
            }
        }
    }
}
