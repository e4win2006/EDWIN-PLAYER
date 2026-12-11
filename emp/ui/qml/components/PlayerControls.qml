import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

GlassPanel {
    id: ctrl
    required property var theme
    property bool playing: false
    property int positionMs: 0
    property int durationMs: 0
    property real volume: 0.85
    property real playbackRate: 1.0
    property int repeatA: -1
    property int repeatB: -1
    property bool isFullscreen: false
    property bool muted: false
    property bool showRemainingTime: false
    property int audioTrackCount: 0
    property int subtitleTrackCount: 0

    signal playPauseClicked()
    signal stopClicked()
    signal seekRequested(int ms)
    signal skipRequested(int deltaMs)
    signal volumeAdjusted(real vol)
    signal muteClicked()
    signal rateChanged(real rate)
    signal toggleABRepeat()
    signal screenshotClicked()
    signal fullscreenClicked()
    signal subtitleClicked()
    signal audioTrackClicked()
    signal videoMenuClicked()
    signal infoClicked()
    signal timeToggleClicked()

    material: "deep"
    cornerRadius: theme.radiusLarge
    luminousBorder: true

    function formatTime(ms) {
        var totalSec = Math.max(0, Math.floor(ms / 1000))
        var h = Math.floor(totalSec / 3600)
        var m = Math.floor((totalSec % 3600) / 60)
        var s = totalSec % 60
        var mm = (m < 10 && h > 0) ? "0" + m : "" + m
        var ss = s < 10 ? "0" + s : "" + s
        return h > 0 ? (h + ":" + mm + ":" + ss) : (mm + ":" + ss)
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 8

        // Seek Timeline
        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            Text {
                text: ctrl.formatTime(ctrl.positionMs)
                color: ctrl.theme.textSecondary
                font.pixelSize: 11
                font.family: "Consolas"
            }

            Slider {
                id: seekSlider
                Layout.fillWidth: true
                from: 0
                to: Math.max(1, ctrl.durationMs)
                value: pressed ? value : ctrl.positionMs
                onMoved: ctrl.seekRequested(Math.floor(value))

                background: Rectangle {
                    x: seekSlider.leftPadding
                    y: seekSlider.topPadding + seekSlider.availableHeight / 2 - height / 2
                    width: seekSlider.availableWidth
                    height: 5
                    radius: 3
                    color: "#33FFFFFF"

                    Rectangle {
                        width: seekSlider.visualPosition * parent.width
                        height: parent.height
                        radius: 3
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0.0; color: ctrl.theme.accentColor }
                            GradientStop { position: 1.0; color: ctrl.theme.secondaryAccent }
                        }
                    }
                }
                handle: Rectangle {
                    x: seekSlider.leftPadding + seekSlider.visualPosition * (seekSlider.availableWidth - width)
                    y: seekSlider.topPadding + seekSlider.availableHeight / 2 - height / 2
                    width: 14; height: 14; radius: 7
                    color: "#FFFFFF"
                    border.width: 2
                    border.color: ctrl.theme.accentColor
                }
            }

            Text {
                text: ctrl.showRemainingTime
                    ? ("-" + ctrl.formatTime(Math.max(0, ctrl.durationMs - ctrl.positionMs)))
                    : ctrl.formatTime(ctrl.durationMs)
                color: ctrl.theme.textSecondary
                font.pixelSize: 11
                font.family: "Consolas"
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: ctrl.timeToggleClicked()
                }
            }
        }

        // Control Buttons Row
        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            // Transport Controls
            GlassButton {
                theme: ctrl.theme
                implicitWidth: 40; implicitHeight: 34
                iconText: "↺"
                onClicked: ctrl.skipRequested(-10000)
            }
            GlassButton {
                theme: ctrl.theme
                primary: true
                implicitWidth: 52; implicitHeight: 38
                cornerRadius: 19
                iconText: ctrl.playing ? "❚❚" : "▶"
                onClicked: ctrl.playPauseClicked()
            }
            GlassButton {
                theme: ctrl.theme
                implicitWidth: 40; implicitHeight: 34
                iconText: "↻"
                onClicked: ctrl.skipRequested(10000)
            }
            GlassButton {
                theme: ctrl.theme
                implicitWidth: 38; implicitHeight: 34
                iconText: "■"
                onClicked: ctrl.stopClicked()
            }

            Item { Layout.fillWidth: true }

            // Speed Selector (0.25x - 4.0x)
            GlassButton {
                theme: ctrl.theme
                implicitWidth: 58; implicitHeight: 32
                text: ctrl.playbackRate.toFixed(2).replace(/\.00$/, "") + "x"
                onClicked: {
                    var rates = [0.5, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0, 0.25]
                    var idx = rates.indexOf(ctrl.playbackRate)
                    var next = rates[(idx + 1) % rates.length]
                    ctrl.rateChanged(next)
                }
            }

            // A-B Repeat
            GlassButton {
                theme: ctrl.theme
                implicitWidth: 56; implicitHeight: 32
                active: ctrl.repeatA >= 0
                text: ctrl.repeatB >= 0 ? "A-B" : (ctrl.repeatA >= 0 ? "A-?" : "A-B")
                onClicked: ctrl.toggleABRepeat()
            }

            // Audio Track Selector (VLC: B)
            GlassButton {
                theme: ctrl.theme
                implicitWidth: 64; implicitHeight: 32
                text: ctrl.audioTrackCount > 0 ? ("♫ " + ctrl.audioTrackCount) : "Audio"
                onClicked: ctrl.audioTrackClicked()
            }

            // Subtitles (VLC: V)
            GlassButton {
                theme: ctrl.theme
                implicitWidth: 58; implicitHeight: 32
                text: ctrl.subtitleTrackCount > 0 ? ("CC " + ctrl.subtitleTrackCount) : "CC"
                onClicked: ctrl.subtitleClicked()
            }

            // Video Aspect / Zoom / Frame
            GlassButton {
                theme: ctrl.theme
                implicitWidth: 54; implicitHeight: 32
                text: "Video"
                onClicked: ctrl.videoMenuClicked()
            }

            // Media Info (VLC: I)
            GlassButton {
                theme: ctrl.theme
                implicitWidth: 34; implicitHeight: 32
                text: "i"
                onClicked: ctrl.infoClicked()
            }

            // Screenshot
            GlassButton {
                theme: ctrl.theme
                implicitWidth: 40; implicitHeight: 32
                iconText: "📷"
                onClicked: ctrl.screenshotClicked()
            }

            // Volume & Mute (VLC: M)
            RowLayout {
                spacing: 4
                Text {
                    text: (ctrl.muted || ctrl.volume <= 0.01) ? "🔇" : "🔊"
                    color: ctrl.theme.textSecondary
                    font.pixelSize: 13
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: ctrl.muteClicked()
                    }
                }
                Slider {
                    Layout.preferredWidth: 74
                    from: 0.0; to: 1.0
                    value: ctrl.volume
                    onMoved: ctrl.volumeAdjusted(value)
                }
            }

            // Fullscreen
            GlassButton {
                theme: ctrl.theme
                implicitWidth: 38; implicitHeight: 32
                iconText: ctrl.isFullscreen ? "⤢" : "⛶"
                onClicked: ctrl.fullscreenClicked()
            }
        }
    }
}
