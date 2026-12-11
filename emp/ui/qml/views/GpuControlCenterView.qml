import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import "../components"

Item {
    id: gpuView
    property var theme: null
    required property var bridge

    property var dash: ({})
    property var policies: []
    property var encoderModes: []
    property string benchmarkSummary: "Click 'Run Capability Check' to verify hardware decoders, encoders & ONNX GPU providers."

    function refresh() {
        dash = bridge.getEgiDashboard()
        policies = bridge.getEgiPolicies()
        encoderModes = bridge.getEgiEncoderModes()
    }

    Component.onCompleted: refresh()
    Connections {
        target: bridge
        function onEgiChanged() { gpuView.refresh() }
        function onEgiBenchmarkFinished(res) {
            gpuView.benchmarkSummary = res.summary || "Capability check complete."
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
                    text: "⚡ Edwin GPU Control Center (EGI)"
                    color: gpuView.theme.textPrimary
                    font.pixelSize: 20; font.bold: true
                }
                Item { Layout.fillWidth: true }
                GlassButton {
                    theme: gpuView.theme
                    primary: true
                    text: "Run Capability Check"
                    onClicked: {
                        gpuView.benchmarkSummary = "Probing GPU decoders, encoders & ONNX providers..."
                        bridge.runEgiCapabilityCheckAsync()
                    }
                }
            }

            // Active GPU & Acceleration Summary
            GlassPanel {
                Layout.fillWidth: true; Layout.preferredHeight: 132
                theme: gpuView.theme; material: "highlight"; luminousBorder: true
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 18; spacing: 6
                    Text {
                        text: "Active GPU: " + (gpuView.dash.activeGpuName || "Detecting...")
                        color: gpuView.theme.accentColor; font.pixelSize: 15; font.bold: true
                    }
                    Text {
                        text: "Decoder: " + (gpuView.dash.activeDecoder || "software") +
                              "  •  Encoder: " + (gpuView.dash.activeEncoder || "libx264") +
                              "  •  AI Provider: " + (gpuView.dash.activeAiProvider || "CPUExecutionProvider")
                        color: gpuView.theme.textPrimary; font.pixelSize: 12
                    }
                    Text {
                        text: "Rendering Backend: " + (gpuView.dash.renderingBackend || "Qt Quick RHI")
                        color: gpuView.theme.textSecondary; font.pixelSize: 12
                    }
                    Text {
                        Layout.fillWidth: true
                        text: gpuView.benchmarkSummary
                        color: gpuView.theme.successColor; font.pixelSize: 11; wrapMode: Text.Wrap
                    }
                }
            }

            // Multi-GPU Policy & Controls
            RowLayout {
                Layout.fillWidth: true; spacing: 14

                GlassPanel {
                    Layout.fillWidth: true; Layout.preferredHeight: 145
                    theme: gpuView.theme; material: "primary"
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 16; spacing: 8
                        Text { text: "Multi-GPU Workload Policy"; color: gpuView.theme.textPrimary; font.pixelSize: 13; font.bold: true }
                        Flow {
                            Layout.fillWidth: true; spacing: 8
                            Repeater {
                                model: gpuView.policies
                                delegate: GlassButton {
                                    required property string modelData
                                    theme: gpuView.theme; implicitHeight: 30
                                    active: gpuView.dash.policy === modelData
                                    text: modelData
                                    onClicked: bridge.setEgiPolicy(modelData)
                                }
                            }
                        }
                    }
                }

                GlassPanel {
                    Layout.fillWidth: true; Layout.preferredHeight: 145
                    theme: gpuView.theme; material: "primary"
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 16; spacing: 8
                        Text { text: "Acceleration Toggles"; color: gpuView.theme.textPrimary; font.pixelSize: 13; font.bold: true }
                        RowLayout {
                            spacing: 12
                            Switch {
                                text: "HW Video Decode"
                                checked: !!gpuView.dash.hwDecodeEnabled
                                onToggled: bridge.setEgiHwDecodeEnabled(checked)
                            }
                            Switch {
                                text: "GPU AI (ONNX)"
                                checked: !!gpuView.dash.aiGpuEnabled
                                onToggled: bridge.setEgiAiGpuEnabled(checked)
                            }
                        }
                        RowLayout {
                            spacing: 8
                            Text { text: "Encoder:"; color: gpuView.theme.textSecondary; font.pixelSize: 12 }
                            Repeater {
                                model: gpuView.encoderModes
                                delegate: GlassButton {
                                    required property string modelData
                                    theme: gpuView.theme; implicitWidth: 82; implicitHeight: 28
                                    active: gpuView.dash.encoderMode === modelData
                                    text: modelData
                                    onClicked: bridge.setEgiEncoderMode(modelData)
                                }
                            }
                        }
                    }
                }
            }

            // Detected Graphics Processors
            Text {
                text: "Detected Graphics Processors (" + (gpuView.dash.gpus ? gpuView.dash.gpus.length : 0) + ")"
                color: gpuView.theme.textPrimary; font.pixelSize: 15; font.bold: true
            }

            Repeater {
                model: gpuView.dash.gpus || []
                delegate: GlassPanel {
                    required property var modelData
                    Layout.fillWidth: true; Layout.preferredHeight: 112
                    theme: gpuView.theme; material: "secondary"
                    luminousBorder: gpuView.dash.activeGpuName === modelData.name

                    RowLayout {
                        anchors.fill: parent; anchors.margins: 16; spacing: 14
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 4
                            RowLayout {
                                spacing: 8
                                Text { text: modelData.name; color: gpuView.theme.textPrimary; font.pixelSize: 14; font.bold: true }
                                Text { text: "[" + modelData.vendor + " • " + modelData.gpuKind.toUpperCase() + "]"; color: gpuView.theme.accentColor; font.pixelSize: 11; font.bold: true }
                            }
                            Text {
                                text: "Driver: " + (modelData.driverVersion || "N/A") +
                                      (modelData.vramTotalMb > 0 ? (" • VRAM: " + modelData.vramUsedMb + "/" + modelData.vramTotalMb + " MB") : "") +
                                      (modelData.utilizationPct > 0 ? (" • Util: " + modelData.utilizationPct + "%") : "") +
                                      (modelData.temperatureC > 0 ? (" • " + modelData.temperatureC + "°C") : "")
                                color: gpuView.theme.textSecondary; font.pixelSize: 12
                            }
                            Text {
                                text: "APIs: " + (modelData.apis ? modelData.apis.join(", ") : "") +
                                      (modelData.encoders && modelData.encoders.length > 0 ? (" • Encoders: " + modelData.encoders.slice(0, 4).join(", ")) : "")
                                color: gpuView.theme.textMuted; font.pixelSize: 11; elide: Text.ElideRight; Layout.fillWidth: true
                            }
                        }
                        GlassButton {
                            theme: gpuView.theme; implicitWidth: 110; implicitHeight: 32
                            text: "Use This GPU"
                            onClicked: bridge.setEgiPreferredGpu(modelData.gpuId)
                        }
                    }
                }
            }

            // CPU Fallback Events
            GlassPanel {
                Layout.fillWidth: true; Layout.preferredHeight: 120
                theme: gpuView.theme; material: "secondary"
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 16; spacing: 6
                    Text { text: "CPU Fallback & Stability Log"; color: gpuView.theme.textPrimary; font.pixelSize: 13; font.bold: true }
                    Text {
                        visible: !gpuView.dash.fallbacks || gpuView.dash.fallbacks.length === 0
                        text: "No hardware fallback events recorded. Hardware acceleration is operating normally."
                        color: gpuView.theme.successColor; font.pixelSize: 12
                    }
                    ListView {
                        visible: gpuView.dash.fallbacks && gpuView.dash.fallbacks.length > 0
                        Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                        model: gpuView.dash.fallbacks || []
                        delegate: Text {
                            required property var modelData
                            text: "• [" + modelData.stage + "] " + modelData.failedBackend + " → " + modelData.fallbackBackend + ": " + modelData.reason
                            color: gpuView.theme.warningColor; font.pixelSize: 11
                        }
                    }
                }
            }
        }
    }
}
