import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import QtQuick.Dialogs
import QtMultimedia
import "../components"

Item {
    id: playerView
    required property var theme
    required property var bridge
    property string currentSource: ""
    property string currentTitle: "No Media Loaded"
    property bool isFullscreen: false
    signal fullscreenToggled()

    property int repeatA: -1
    property int repeatB: -1
    property bool controlsVisible: true
    property string activeSubtitleText: ""
    property bool showRemainingTime: false
    property bool showInfoPanel: false

    // Enumerated tracks from FFprobe + QtMultimedia
    property var audioTracks: []
    property var subtitleTracks: []
    property int activeAudioIdx: 0
    property int activeSubtitleIdx: -1   // -1 = Disabled
    property var mediaInfo: ({})
    property string osdText: ""
    property int aspectModeIdx: 0      // 0: PreserveAspectFit, 1: PreserveAspectCrop, 2: Stretch
    property real zoomScale: 1.0

    readonly property bool isPlaying: mediaPlayer.playbackState === MediaPlayer.PlayingState
    readonly property bool hasVideo: mediaPlayer.hasVideo

    function showOsd(msg) {
        osdText = msg
        osdTimer.restart()
    }

    function openAndPlay(sourceUrl, title) {
        currentSource = sourceUrl
        currentTitle = title || sourceUrl
        repeatA = -1
        repeatB = -1
        zoomScale = 1.0
        bridge.clearExternalSubtitle()
        activeSubtitleText = ""

        var info = bridge.inspectMediaFile(sourceUrl)
        mediaInfo = info
        audioTracks = info.audioTracks || []
        subtitleTracks = info.subtitleTracks || []

        mediaPlayer.source = sourceUrl
        mediaPlayer.play()
        bridge.recordPlayback(sourceUrl, 0)

        // Apply EAI recommended audio track if available, else default 0
        if (info.recommendedAudioIndex >= 0 && info.recommendedAudioIndex < audioTracks.length) {
            selectAudioTrack(info.recommendedAudioIndex, false)
        } else if (audioTracks.length > 0) {
            activeAudioIdx = 0
            mediaPlayer.activeAudioTrack = 0
        }

        // Apply EAI recommended subtitle track or auto-discovered external subtitle
        if (info.recommendedSubtitleIndex >= -1) {
            selectSubtitleTrack(info.recommendedSubtitleIndex, false)
        } else if (info.discoveredSubtitles && info.discoveredSubtitles.length > 0) {
            var extIdx = subtitleTracks.findIndex(function(s){ return s.kind === "external" })
            if (extIdx >= 0) selectSubtitleTrack(extIdx, false)
        }

        if (info.eaiNote) {
            showOsd("EAI: " + info.eaiNote)
        }
    }

    function selectAudioTrack(idx, recordObservation) {
        if (idx < 0) {
            activeAudioIdx = -1
            mediaPlayer.activeAudioTrack = -1
            showOsd("Audio: Disabled")
            return
        }
        if (idx >= audioTracks.length) return
        var pos = mediaPlayer.position
        activeAudioIdx = idx
        mediaPlayer.activeAudioTrack = idx
        if (mediaPlayer.position !== pos) mediaPlayer.position = pos
        var tr = audioTracks[idx]
        showOsd("Audio: " + (tr.label || ("Track " + (idx + 1))))
        if (recordObservation && tr.language) {
            bridge.observePreference("audio_language", tr.language)
        }
    }

    function selectSubtitleTrack(idx, recordObservation) {
        if (idx < 0) {
            activeSubtitleIdx = -1
            mediaPlayer.activeSubtitleTrack = -1
            bridge.clearExternalSubtitle()
            activeSubtitleText = ""
            showOsd("Subtitles: Disabled")
            if (recordObservation) bridge.observePreference("subtitle_language", "disabled")
            return
        }
        if (idx >= subtitleTracks.length) return
        activeSubtitleIdx = idx
        var tr = subtitleTracks[idx]
        if (tr.kind === "embedded") {
            bridge.clearExternalSubtitle()
            activeSubtitleText = ""
            mediaPlayer.activeSubtitleTrack = tr.index
        } else {
            mediaPlayer.activeSubtitleTrack = -1
            bridge.loadSubtitleFile(tr.path)
        }
        showOsd("Subtitles: " + (tr.label || ("Track " + (idx + 1))))
        if (recordObservation && tr.language) {
            bridge.observePreference("subtitle_language", tr.language)
        }
    }

    function cycleAudioTrack() {
        if (audioTracks.length === 0) {
            showOsd("No audio tracks")
            return
        }
        var next = (activeAudioIdx + 1) % audioTracks.length
        selectAudioTrack(next, true)
    }

    function cycleSubtitleTrack() {
        if (subtitleTracks.length === 0) {
            showOsd("No subtitle tracks")
            return
        }
        var next = activeSubtitleIdx + 1
        if (next >= subtitleTracks.length) next = -1
        selectSubtitleTrack(next, true)
    }

    function handleShortcutAction(actionId) {
        switch (actionId) {
        case "play_pause":
            if (isPlaying) mediaPlayer.pause(); else mediaPlayer.play()
            showOsd(isPlaying ? "Paused" : "Playing")
            return true
        case "stop":
            mediaPlayer.stop()
            showOsd("Stopped")
            return true
        case "mute":
            audioOut.muted = !audioOut.muted
            showOsd(audioOut.muted ? "Muted" : "Unmuted")
            return true
        case "vol_up":
            audioOut.volume = Math.min(1.0, audioOut.volume + 0.05)
            showOsd("Volume: " + Math.round(audioOut.volume * 100) + "%")
            return true
        case "vol_down":
            audioOut.volume = Math.max(0.0, audioOut.volume - 0.05)
            showOsd("Volume: " + Math.round(audioOut.volume * 100) + "%")
            return true
        case "seek_back":
            mediaPlayer.position = Math.max(0, mediaPlayer.position - 10000)
            showOsd("-10s")
            return true
        case "seek_forward":
            mediaPlayer.position = Math.min(mediaPlayer.duration, mediaPlayer.position + 10000)
            showOsd("+10s")
            return true
        case "seek_fine_back":
            mediaPlayer.position = Math.max(0, mediaPlayer.position - 3000)
            showOsd("-3s")
            return true
        case "seek_fine_forward":
            mediaPlayer.position = Math.min(mediaPlayer.duration, mediaPlayer.position + 3000)
            showOsd("+3s")
            return true
        case "speed_up":
            mediaPlayer.playbackRate = Math.min(4.0, Math.round((mediaPlayer.playbackRate + 0.25) * 100) / 100)
            bridge.observePreference("playback_speed", mediaPlayer.playbackRate.toString())
            showOsd("Speed: " + mediaPlayer.playbackRate.toFixed(2) + "x")
            return true
        case "speed_down":
            mediaPlayer.playbackRate = Math.max(0.25, Math.round((mediaPlayer.playbackRate - 0.25) * 100) / 100)
            bridge.observePreference("playback_speed", mediaPlayer.playbackRate.toString())
            showOsd("Speed: " + mediaPlayer.playbackRate.toFixed(2) + "x")
            return true
        case "speed_fine_up":
            mediaPlayer.playbackRate = Math.min(4.0, Math.round((mediaPlayer.playbackRate + 0.1) * 100) / 100)
            showOsd("Speed: " + mediaPlayer.playbackRate.toFixed(2) + "x")
            return true
        case "speed_fine_down":
            mediaPlayer.playbackRate = Math.max(0.25, Math.round((mediaPlayer.playbackRate - 0.1) * 100) / 100)
            showOsd("Speed: " + mediaPlayer.playbackRate.toFixed(2) + "x")
            return true
        case "cycle_audio":
            cycleAudioTrack()
            return true
        case "toggle_subtitles":
            cycleSubtitleTrack()
            return true
        case "sub_delay_down":
            var d1 = bridge.adjustSubtitleDelayMs(-50)
            showOsd("Subtitle Delay: " + d1 + " ms")
            return true
        case "sub_delay_up":
            var d2 = bridge.adjustSubtitleDelayMs(50)
            showOsd("Subtitle Delay: " + d2 + " ms")
            return true
        case "sub_speed_down":
            var s1 = bridge.adjustSubtitleSpeed(-0.05)
            showOsd("Subtitle Speed: " + s1.toFixed(2) + "x")
            return true
        case "sub_speed_up":
            var s2 = bridge.adjustSubtitleSpeed(0.05)
            showOsd("Subtitle Speed: " + s2.toFixed(2) + "x")
            return true
        case "cycle_aspect":
            aspectModeIdx = (aspectModeIdx + 1) % 3
            var labels = ["Default (Fit)", "Crop to Fill", "Stretch"]
            showOsd("Aspect: " + labels[aspectModeIdx])
            return true
        case "cycle_zoom":
            var zooms = [1.0, 1.25, 1.5, 2.0, 0.75]
            var zi = zooms.indexOf(zoomScale)
            zoomScale = zooms[(zi + 1) % zooms.length]
            showOsd("Zoom: " + Math.round(zoomScale * 100) + "%")
            return true
        case "next_frame":
            mediaPlayer.pause()
            mediaPlayer.position = Math.min(mediaPlayer.duration, mediaPlayer.position + 33)
            showOsd("Next Frame (+33 ms)")
            return true
        case "time_display":
            showRemainingTime = !showRemainingTime
            showOsd(showRemainingTime ? "Time: Remaining" : "Time: Elapsed")
            return true
        case "media_info":
            showInfoPanel = !showInfoPanel
            return true
        }
        return false
    }

    MediaPlayer {
        id: mediaPlayer
        audioOutput: AudioOutput {
            id: audioOut
            volume: 0.85
        }
        videoOutput: videoSurface
        onPositionChanged: (pos) => {
            playerView.activeSubtitleText = bridge.getSubtitleAt(pos)
            if (playerView.repeatA >= 0 && playerView.repeatB > playerView.repeatA && pos >= playerView.repeatB) {
                mediaPlayer.position = playerView.repeatA
            }
        }
    }

    FileDialog {
        id: subDialog
        title: "Load Subtitle File (SRT, VTT, ASS, SSA, ZIP)"
        nameFilters: ["Subtitles (*.srt *.vtt *.ass *.ssa *.sub *.zip)"]
        onAccepted: {
            if (bridge.loadSubtitleFile(selectedFile.toString())) {
                playerView.activeSubtitleIdx = playerView.subtitleTracks.length
                playerView.showOsd("Loaded External Subtitle")
            }
        }
    }

    // Audio Track Selection Menu
    Menu {
        id: audioMenu
        title: "Audio Track"
        Repeater {
            model: playerView.audioTracks
            MenuItem {
                required property var modelData
                required property int index
                text: (playerView.activeAudioIdx === index ? "✓ " : "   ") + modelData.label
                onTriggered: playerView.selectAudioTrack(index, true)
            }
        }
        MenuSeparator {}
        MenuItem {
            text: (playerView.activeAudioIdx === -1 ? "✓ " : "   ") + "Disable Audio"
            onTriggered: playerView.selectAudioTrack(-1, false)
        }
    }

    // Subtitle Selection Menu
    Menu {
        id: subtitleMenu
        title: "Subtitles"
        MenuItem {
            text: (playerView.activeSubtitleIdx === -1 ? "✓ " : "   ") + "Disable Subtitles"
            onTriggered: playerView.selectSubtitleTrack(-1, true)
        }
        MenuSeparator {}
        Repeater {
            model: playerView.subtitleTracks
            MenuItem {
                required property var modelData
                required property int index
                text: (playerView.activeSubtitleIdx === index ? "✓ " : "   ") + modelData.label
                onTriggered: playerView.selectSubtitleTrack(index, true)
            }
        }
        MenuSeparator {}
        MenuItem {
            text: "Load Subtitle File..."
            onTriggered: subDialog.open()
        }
        MenuItem {
            text: "Delay -50 ms (J)"
            onTriggered: playerView.handleShortcutAction("sub_delay_down")
        }
        MenuItem {
            text: "Delay +50 ms (K)"
            onTriggered: playerView.handleShortcutAction("sub_delay_up")
        }
    }

    // Video Options Menu
    Menu {
        id: videoMenu
        title: "Video"
        MenuItem {
            text: "Cycle Aspect Ratio (A)"
            onTriggered: playerView.handleShortcutAction("cycle_aspect")
        }
        MenuItem {
            text: "Cycle Zoom (Z)"
            onTriggered: playerView.handleShortcutAction("cycle_zoom")
        }
        MenuItem {
            text: "Next Frame (E)"
            onTriggered: playerView.handleShortcutAction("next_frame")
        }
        MenuItem {
            text: "Media Information (I)"
            onTriggered: playerView.showInfoPanel = !playerView.showInfoPanel
        }
    }

    // Immersive Midnight Canvas
    Rectangle {
        anchors.fill: parent
        radius: playerView.isFullscreen ? 0 : playerView.theme.radiusLarge
        color: "#04060A"
        clip: true

        // Drag-and-drop for media or subtitles
        DropArea {
            anchors.fill: parent
            onDropped: (drop) => {
                if (drop.hasUrls && drop.urls.length > 0) {
                    var u = drop.urls[0].toString()
                    var low = u.toLowerCase()
                    if (low.endsWith(".srt") || low.endsWith(".vtt") || low.endsWith(".ass") || low.endsWith(".ssa") || low.endsWith(".zip")) {
                        if (bridge.loadSubtitleFile(u)) playerView.showOsd("Subtitle Loaded")
                    } else {
                        playerView.openAndPlay(u, u.split("/").pop())
                    }
                }
            }
        }

        // Video Output Surface
        VideoOutput {
            id: videoSurface
            anchors.fill: parent
            visible: mediaPlayer.hasVideo
            scale: playerView.zoomScale
            fillMode: playerView.aspectModeIdx === 1
                ? VideoOutput.PreserveAspectCrop
                : (playerView.aspectModeIdx === 2 ? VideoOutput.Stretch : VideoOutput.PreserveAspectFit)
        }

        // Now Playing Audio Experience (when no video track)
        Item {
            anchors.fill: parent
            visible: !mediaPlayer.hasVideo

            Rectangle {
                width: 340; height: 340; radius: 170
                anchors.centerIn: parent
                anchors.verticalCenterOffset: -40
                gradient: Gradient {
                    GradientStop { position: 0.0; color: Qt.rgba(playerView.theme.accentColor.r, playerView.theme.accentColor.g, playerView.theme.accentColor.b, 0.25) }
                    GradientStop { position: 1.0; color: "transparent" }
                }
            }

            ColumnLayout {
                anchors.centerIn: parent
                anchors.verticalCenterOffset: -30
                spacing: 16

                GlassPanel {
                    Layout.alignment: Qt.AlignHCenter
                    width: 180; height: 180
                    theme: playerView.theme
                    material: "highlight"
                    cornerRadius: 32
                    luminousBorder: true
                    Text {
                        anchors.centerIn: parent
                        text: "♫"
                        color: playerView.theme.accentColor
                        font.pixelSize: 68
                    }
                }

                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: playerView.currentTitle
                    color: "#F8FAFC"
                    font.pixelSize: 20
                    font.bold: true
                }

                AudioVisualizer {
                    Layout.alignment: Qt.AlignHCenter
                    width: 340; height: 54
                    theme: playerView.theme
                    playing: playerView.isPlaying
                }
            }
        }

        // External Subtitle Overlay
        Rectangle {
            visible: playerView.activeSubtitleText.length > 0
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: controlsBar.top
            anchors.bottomMargin: 16
            width: subLabel.implicitWidth + 24
            height: subLabel.implicitHeight + 12
            radius: 8
            color: "#AA000000"
            Text {
                id: subLabel
                anchors.centerIn: parent
                text: playerView.activeSubtitleText
                color: "#FFFFFF"
                font.pixelSize: 18
                horizontalAlignment: Text.AlignHCenter
            }
        }

        // Liquid Glass OSD Toast
        GlassPanel {
            visible: playerView.osdText.length > 0
            anchors.top: parent.top
            anchors.right: parent.right
            anchors.margins: 18
            width: osdLabel.implicitWidth + 28
            height: 36
            theme: playerView.theme
            material: "deep"
            cornerRadius: 12
            luminousBorder: true
            Text {
                id: osdLabel
                anchors.centerIn: parent
                text: playerView.osdText
                color: playerView.theme.textPrimary
                font.pixelSize: 12
                font.weight: Font.DemiBold
            }
        }

        Timer {
            id: osdTimer
            interval: 2200
            onTriggered: playerView.osdText = ""
        }

        // Media Information Overlay (VLC: I)
        GlassPanel {
            visible: playerView.showInfoPanel
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.margins: 18
            width: 380
            height: 240
            theme: playerView.theme
            material: "deep"
            luminousBorder: true
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 16; spacing: 6
                RowLayout {
                    Layout.fillWidth: true
                    Text { text: "Media Information"; color: playerView.theme.accentColor; font.pixelSize: 14; font.bold: true }
                    Item { Layout.fillWidth: true }
                    GlassButton { theme: playerView.theme; implicitWidth: 28; implicitHeight: 24; text: "✕"; onClicked: playerView.showInfoPanel = false }
                }
                Text { text: "Title: " + (playerView.mediaInfo.title || playerView.currentTitle); color: playerView.theme.textPrimary; font.pixelSize: 12; elide: Text.ElideRight; Layout.fillWidth: true }
                Text { text: "Format: " + (playerView.mediaInfo.formatName || "N/A") + " • " + (playerView.mediaInfo.resolution || ""); color: playerView.theme.textSecondary; font.pixelSize: 12 }
                Text { text: "Video: " + (playerView.mediaInfo.videoCodec || "None") + (playerView.mediaInfo.isHdr ? " (HDR10)" : ""); color: playerView.theme.textSecondary; font.pixelSize: 12 }
                Text { text: "Audio Tracks: " + playerView.audioTracks.length + " • Subtitles: " + playerView.subtitleTracks.length; color: playerView.theme.textSecondary; font.pixelSize: 12 }
                Text {
                    visible: !!(playerView.mediaInfo.eaiNote)
                    text: "EAI: " + (playerView.mediaInfo.eaiNote || "")
                    color: playerView.theme.successColor; font.pixelSize: 11; wrapMode: Text.Wrap; Layout.fillWidth: true
                }
            }
        }

        // Hover / Idle Control Visibility
        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            propagateComposedEvents: true
            onPositionChanged: {
                playerView.controlsVisible = true
                idleTimer.restart()
            }
            onClicked: (mouse) => { mouse.accepted = false }
        }

        Timer {
            id: idleTimer
            interval: 3500
            running: playerView.isPlaying && mediaPlayer.hasVideo
            onTriggered: playerView.controlsVisible = false
        }

        // Floating Liquid Glass Playback Controls
        PlayerControls {
            id: controlsBar
            theme: playerView.theme
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.margins: 18
            height: 108
            opacity: playerView.controlsVisible ? 1.0 : 0.0
            Behavior on opacity { NumberAnimation { duration: playerView.theme.animNormal } }

            playing: playerView.isPlaying
            positionMs: mediaPlayer.position
            durationMs: mediaPlayer.duration
            volume: audioOut.volume
            muted: audioOut.muted
            playbackRate: mediaPlayer.playbackRate
            repeatA: playerView.repeatA
            repeatB: playerView.repeatB
            isFullscreen: playerView.isFullscreen
            showRemainingTime: playerView.showRemainingTime
            audioTrackCount: playerView.audioTracks.length
            subtitleTrackCount: playerView.subtitleTracks.length

            onPlayPauseClicked: playerView.handleShortcutAction("play_pause")
            onStopClicked: playerView.handleShortcutAction("stop")
            onSeekRequested: (ms) => { mediaPlayer.position = ms }
            onSkipRequested: (deltaMs) => { mediaPlayer.position = Math.max(0, mediaPlayer.position + deltaMs) }
            onVolumeAdjusted: (vol) => { audioOut.volume = vol }
            onMuteClicked: playerView.handleShortcutAction("mute")
            onRateChanged: (rate) => {
                mediaPlayer.playbackRate = rate
                bridge.observePreference("playback_speed", rate.toString())
            }
            onToggleABRepeat: {
                if (playerView.repeatA < 0) playerView.repeatA = mediaPlayer.position
                else if (playerView.repeatB < 0) playerView.repeatB = mediaPlayer.position
                else { playerView.repeatA = -1; playerView.repeatB = -1 }
            }
            onScreenshotClicked: {
                if (playerView.currentSource) {
                    var saved = bridge.captureScreenshot(playerView.currentSource, mediaPlayer.position / 1000.0)
                    if (saved) playerView.showOsd("Screenshot Saved")
                }
            }
            onAudioTrackClicked: audioMenu.popup()
            onSubtitleClicked: subtitleMenu.popup()
            onVideoMenuClicked: videoMenu.popup()
            onInfoClicked: playerView.showInfoPanel = !playerView.showInfoPanel
            onTimeToggleClicked: playerView.showRemainingTime = !playerView.showRemainingTime
            onFullscreenClicked: playerView.fullscreenToggled()
        }
    }
}
