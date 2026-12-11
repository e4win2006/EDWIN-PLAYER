import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import "../components"

Item {
    id: eaiView
    property var theme: null
    required property var bridge

    property var dash: ({})
    property var modes: []
    property var profiles: []

    function refresh() {
        dash = bridge.getEaiDashboard()
        modes = bridge.getEaiModes()
        profiles = bridge.getOptimizationProfiles()
    }

    Component.onCompleted: refresh()
    Connections {
        target: bridge
        function onEaiChanged() { eaiView.refresh() }
    }

    Timer {
        interval: 2500
        running: eaiView.visible
        repeat: true
        onTriggered: eaiView.refresh()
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
                    text: "✦ Edwin Adaptive Intelligence (EAI)"
                    color: eaiView.theme.textPrimary
                    font.pixelSize: 20; font.bold: true
                }
                Item { Layout.fillWidth: true }
                GlassButton {
                    theme: eaiView.theme
                    text: (eaiView.dash.learningPaused ? "▶ Resume Learning" : "❚❚ Pause Learning")
                    active: !!eaiView.dash.learningPaused
                    onClicked: bridge.setEaiLearningPaused(!eaiView.dash.learningPaused)
                }
                GlassButton {
                    theme: eaiView.theme
                    text: "Reset Learned Data"
                    onClicked: bridge.resetEaiPreferences()
                }
            }

            // Operating Mode Selector
            GlassPanel {
                Layout.fillWidth: true; Layout.preferredHeight: 100
                theme: eaiView.theme; material: "primary"; luminousBorder: true
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 16; spacing: 10
                    Text {
                        text: "Operating Mode (Local Privacy-First Learning)"
                        color: eaiView.theme.textPrimary; font.pixelSize: 13; font.bold: true
                    }
                    RowLayout {
                        spacing: 10
                        Repeater {
                            model: eaiView.modes
                            delegate: GlassButton {
                                required property string modelData
                                theme: eaiView.theme
                                active: eaiView.dash.mode === modelData
                                primary: eaiView.dash.mode === modelData
                                text: modelData
                                onClicked: bridge.setEaiMode(modelData)
                            }
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 14

                // Hardware Profiling Card
                GlassPanel {
                    Layout.fillWidth: true; Layout.preferredHeight: 200
                    theme: eaiView.theme; material: "secondary"
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 16; spacing: 6
                        Text { text: "Hardware Profiling & Telemetry"; color: eaiView.theme.accentColor; font.pixelSize: 13; font.bold: true }
                        Text {
                            text: "CPU: " + (eaiView.dash.hardware ? eaiView.dash.hardware.cores + " cores • " + eaiView.dash.hardware.cpuPercent + "% load" : "")
                            color: eaiView.theme.textPrimary; font.pixelSize: 12
                        }
                        Text {
                            text: "RAM: " + (eaiView.dash.hardware ? eaiView.dash.hardware.availableRamGb + " GB free / " + eaiView.dash.hardware.totalRamGb + " GB (" + eaiView.dash.hardware.ramPercent + "%)" : "")
                            color: eaiView.theme.textPrimary; font.pixelSize: 12
                        }
                        Text {
                            text: "HW Decode Backends: " + (eaiView.dash.hardware && eaiView.dash.hardware.hwAccels.length > 0 ? eaiView.dash.hardware.hwAccels.join(", ") : "Software fallback")
                            color: eaiView.theme.textSecondary; font.pixelSize: 11; wrapMode: Text.Wrap; Layout.fillWidth: true
                        }
                        Text {
                            text: "Recommended Profile: " + (eaiView.dash.recommendedProfile || "Balanced Performance")
                            color: eaiView.theme.successColor; font.pixelSize: 12; font.bold: true
                        }
                    }
                }

                // Optimization Profile Selector
                GlassPanel {
                    Layout.fillWidth: true; Layout.preferredHeight: 200
                    theme: eaiView.theme; material: "secondary"
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 16; spacing: 8
                        Text { text: "Optimization Profile"; color: eaiView.theme.accentColor; font.pixelSize: 13; font.bold: true }
                        Flow {
                            Layout.fillWidth: true; spacing: 8
                            Repeater {
                                model: eaiView.profiles
                                delegate: GlassButton {
                                    required property string modelData
                                    theme: eaiView.theme
                                    implicitHeight: 32
                                    active: eaiView.dash.optimizationProfile === modelData
                                    text: modelData
                                    onClicked: bridge.setEaiOptimizationProfile(modelData)
                                }
                            }
                        }
                    }
                }
            }

            // Learned Preferences & Explainable Adaptations
            RowLayout {
                Layout.fillWidth: true
                spacing: 14

                GlassPanel {
                    Layout.fillWidth: true; Layout.preferredHeight: 210
                    theme: eaiView.theme; material: "primary"
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 16; spacing: 8
                        Text { text: "Learned Audio & Subtitle Preferences"; color: eaiView.theme.textPrimary; font.pixelSize: 13; font.bold: true }
                        Text {
                            Layout.fillWidth: true; wrapMode: Text.Wrap
                            text: "Audio Languages: " + (eaiView.dash.learnedAudioLanguages && eaiView.dash.learnedAudioLanguages.length > 0
                                ? eaiView.dash.learnedAudioLanguages.map(function(x){ return x.value.toUpperCase() + " (" + x.observations + "x" + (x.locked ? " 🔒" : "") + ")" }).join(", ")
                                : "None learned yet (select audio tracks twice to learn)")
                            color: eaiView.theme.textSecondary; font.pixelSize: 12
                        }
                        Text {
                            Layout.fillWidth: true; wrapMode: Text.Wrap
                            text: "Subtitle Languages: " + (eaiView.dash.learnedSubtitleLanguages && eaiView.dash.learnedSubtitleLanguages.length > 0
                                ? eaiView.dash.learnedSubtitleLanguages.map(function(x){ return x.value.toUpperCase() + " (" + x.observations + "x" + (x.locked ? " 🔒" : "") + ")" }).join(", ")
                                : "None learned yet")
                            color: eaiView.theme.textSecondary; font.pixelSize: 12
                        }
                        RowLayout {
                            spacing: 8
                            GlassButton { theme: eaiView.theme; implicitHeight: 30; text: "Lock Audio: ENG"; onClicked: bridge.lockEaiPreference("audio_language", "eng") }
                            GlassButton { theme: eaiView.theme; implicitHeight: 30; text: "Lock Audio: MAL"; onClicked: bridge.lockEaiPreference("audio_language", "mal") }
                            GlassButton { theme: eaiView.theme; implicitHeight: 30; text: "Lock Sub: ENG"; onClicked: bridge.lockEaiPreference("subtitle_language", "eng") }
                        }
                    }
                }

                GlassPanel {
                    Layout.fillWidth: true; Layout.preferredHeight: 210
                    theme: eaiView.theme; material: "primary"
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 16; spacing: 8
                        Text { text: "Explainable Adaptations Log"; color: eaiView.theme.textPrimary; font.pixelSize: 13; font.bold: true }
                        ListView {
                            Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 4
                            model: eaiView.dash.recentAdaptations || []
                            delegate: Text {
                                required property var modelData
                                width: ListView.view.width
                                text: "• [" + modelData.category + "] " + modelData.explanation
                                color: eaiView.theme.textSecondary; font.pixelSize: 11; wrapMode: Text.Wrap
                            }
                        }
                    }
                }
            }
        }
    }
}
