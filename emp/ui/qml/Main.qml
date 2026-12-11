import QtQuick
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "theme"
import "components"
import "views"

ApplicationWindow {
    id: root
    width: 1320
    height: 820
    minimumWidth: 960
    minimumHeight: 620
    visible: true
    title: "Edwin Media Player 2.0 (EMP)"
    color: theme.windowBg

    property string activePage: "home"
    property bool isFullscreen: visibility === Window.FullScreen

    LiquidGlassTheme {
        id: theme
    }

    FileDialog {
        id: openMediaDialog
        title: "Open Audio, Video, or Encoded Document"
        nameFilters: [
            "All Supported Media & Docs (*.mp4 *.mkv *.avi *.mov *.wmv *.flv *.webm *.mpeg *.mpg *.ts *.m2ts *.3gp *.vob *.ogv *.mp3 *.flac *.wav *.aac *.m4a *.ogg *.opus *.wma *.alac *.aiff *.ape *.amr *.mid *.txt *.pdf *.html *.xml *.json *.md *.csv)",
            "All files (*)"
        ]
        onAccepted: {
            var url = selectedFile.toString()
            var lower = url.toLowerCase()
            if (lower.endsWith(".txt") || lower.endsWith(".pdf") || lower.endsWith(".html") || lower.endsWith(".xml") || lower.endsWith(".json") || lower.endsWith(".md") || lower.endsWith(".csv")) {
                root.activePage = "document_decoder"
                empBridge.inspectDocumentAsync(url)
            } else {
                root.playMedia(url, url.split("/").pop())
            }
        }
    }

    function playMedia(mediaUrl, title) {
        activePage = "player"
        playerView.openAndPlay(mediaUrl, title)
    }

    function toggleFullscreen() {
        if (root.visibility === Window.FullScreen) {
            root.showNormal()
        } else {
            root.showFullScreen()
        }
    }

    function eventToKeySequence(event) {
        var parts = []
        if (event.modifiers & Qt.ControlModifier) parts.push("Ctrl")
        if (event.modifiers & Qt.ShiftModifier) parts.push("Shift")
        if (event.modifiers & Qt.AltModifier) parts.push("Alt")

        var keyMap = {}
        keyMap[Qt.Key_Space] = "Space"
        keyMap[Qt.Key_Escape] = "Esc"
        keyMap[Qt.Key_Left] = "Left"
        keyMap[Qt.Key_Right] = "Right"
        keyMap[Qt.Key_Up] = "Up"
        keyMap[Qt.Key_Down] = "Down"
        keyMap[Qt.Key_Plus] = "+"
        keyMap[Qt.Key_Equal] = "+"
        keyMap[Qt.Key_Minus] = "-"
        keyMap[Qt.Key_BracketLeft] = "["
        keyMap[Qt.Key_BracketRight] = "]"

        var k = keyMap[event.key] || ""
        if (!k && event.key >= Qt.Key_A && event.key <= Qt.Key_Z) {
            k = String.fromCharCode(event.key)
        }
        if (!k) return ""
        parts.push(k)
        return parts.join("+")
    }

    // Global VLC-compatible Keyboard Shortcut Handler
    Shortcut { sequence: "Space"; onActivated: playerView.handleShortcutAction("play_pause") }
    Shortcut { sequence: "F"; onActivated: root.toggleFullscreen() }
    Shortcut { sequence: "Esc"; onActivated: { if (root.isFullscreen) root.showNormal() } }
    Shortcut { sequence: "Ctrl+Q"; onActivated: Qt.quit() }
    Shortcut { sequence: "Ctrl+O"; onActivated: openMediaDialog.open() }
    Shortcut { sequence: "Ctrl+P"; onActivated: root.activePage = "settings" }
    Shortcut { sequence: "Ctrl+L"; onActivated: root.activePage = "playlists" }
    Shortcut { sequence: "Ctrl+E"; onActivated: root.activePage = "equalizer" }
    Shortcut { sequence: "Ctrl+D"; onActivated: root.activePage = "document_decoder" }
    Shortcut { sequence: "Ctrl+I"; onActivated: root.activePage = "intelligence" }
    Shortcut { sequence: "M"; onActivated: playerView.handleShortcutAction("mute") }
    Shortcut { sequence: "V"; onActivated: playerView.handleShortcutAction("toggle_subtitles") }
    Shortcut { sequence: "B"; onActivated: playerView.handleShortcutAction("cycle_audio") }
    Shortcut { sequence: "T"; onActivated: playerView.handleShortcutAction("time_display") }
    Shortcut { sequence: "S"; onActivated: playerView.handleShortcutAction("stop") }
    Shortcut { sequence: "Z"; onActivated: playerView.handleShortcutAction("cycle_zoom") }
    Shortcut { sequence: "A"; onActivated: playerView.handleShortcutAction("cycle_aspect") }
    Shortcut { sequence: "J"; onActivated: playerView.handleShortcutAction("sub_delay_down") }
    Shortcut { sequence: "K"; onActivated: playerView.handleShortcutAction("sub_delay_up") }
    Shortcut { sequence: "G"; onActivated: playerView.handleShortcutAction("sub_speed_down") }
    Shortcut { sequence: "H"; onActivated: playerView.handleShortcutAction("sub_speed_up") }
    Shortcut { sequence: "+"; onActivated: playerView.handleShortcutAction("speed_up") }
    Shortcut { sequence: "-"; onActivated: playerView.handleShortcutAction("speed_down") }
    Shortcut { sequence: "["; onActivated: playerView.handleShortcutAction("speed_fine_down") }
    Shortcut { sequence: "]"; onActivated: playerView.handleShortcutAction("speed_fine_up") }
    Shortcut { sequence: "Left"; onActivated: playerView.handleShortcutAction("seek_back") }
    Shortcut { sequence: "Right"; onActivated: playerView.handleShortcutAction("seek_forward") }
    Shortcut { sequence: "Shift+Left"; onActivated: playerView.handleShortcutAction("seek_fine_back") }
    Shortcut { sequence: "Shift+Right"; onActivated: playerView.handleShortcutAction("seek_fine_forward") }
    Shortcut { sequence: "Up"; onActivated: playerView.handleShortcutAction("vol_up") }
    Shortcut { sequence: "Down"; onActivated: playerView.handleShortcutAction("vol_down") }
    Shortcut { sequence: "E"; onActivated: playerView.handleShortcutAction("next_frame") }
    Shortcut { sequence: "I"; onActivated: playerView.handleShortcutAction("media_info") }

    // Ambient Liquid Glass Background Gradient
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: theme.windowBg }
            GradientStop { position: 1.0; color: theme.windowBgSecondary }
        }

        // Subtle atmospheric cyan & violet glow orbs
        Rectangle {
            width: 520; height: 520; radius: 260
            x: -120; y: -120
            color: Qt.rgba(theme.accentColor.r, theme.accentColor.g, theme.accentColor.b, theme.darkMode ? 0.09 : 0.14)
        }
        Rectangle {
            width: 460; height: 460; radius: 230
            anchors.right: parent.right; anchors.bottom: parent.bottom
            anchors.rightMargin: -100; anchors.bottomMargin: -100
            color: Qt.rgba(theme.secondaryAccent.r, theme.secondaryAccent.g, theme.secondaryAccent.b, theme.darkMode ? 0.08 : 0.12)
        }
    }

    RowLayout {
        anchors.fill: parent
        anchors.margins: root.isFullscreen ? 0 : 14
        spacing: 14

        // Floating Glass Sidebar (hidden in fullscreen)
        Sidebar {
            visible: !root.isFullscreen
            Layout.preferredWidth: 215
            Layout.fillHeight: true
            theme: theme
            currentPage: root.activePage
            onNavigate: (pageId) => { root.activePage = pageId }
            onOpenFileRequested: openMediaDialog.open()
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12

            // Floating Glass Top Toolbar (hidden in fullscreen)
            TopToolbar {
                visible: !root.isFullscreen
                Layout.fillWidth: true
                Layout.preferredHeight: 56
                theme: theme
                nowPlayingTitle: playerView.currentTitle
                isPlaying: playerView.isPlaying
                onSearchSubmitted: (q) => {
                    root.activePage = "home"
                    empBridge.askIntelligence(q)
                }
                onToggleThemeRequested: theme.darkMode = !theme.darkMode
                onOpenPlayerRequested: root.activePage = "player"
                onOpenSettingsRequested: root.activePage = "settings"
            }

            // Main Content Router
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true

                HomeView {
                    anchors.fill: parent
                    visible: root.activePage === "home"
                    theme: theme
                    bridge: empBridge
                    onPlayMediaRequested: (u, t) => root.playMedia(u, t)
                    onNavigateRequested: (p) => { root.activePage = p }
                }

                LibraryView {
                    anchors.fill: parent
                    visible: root.activePage === "library" || root.activePage === "music" || root.activePage === "videos"
                    theme: theme
                    bridge: empBridge
                    filterType: root.activePage === "music" ? "audio" : (root.activePage === "videos" ? "video" : "")
                    heading: root.activePage === "music" ? "♫ Music" : (root.activePage === "videos" ? "▶ Videos" : "▤ Media Library")
                    onPlayMediaRequested: (u, t) => root.playMedia(u, t)
                }

                PlayerView {
                    id: playerView
                    anchors.fill: parent
                    visible: root.activePage === "player"
                    theme: theme
                    bridge: empBridge
                    isFullscreen: root.isFullscreen
                    onFullscreenToggled: root.toggleFullscreen()
                }

                PlaylistsView {
                    anchors.fill: parent
                    visible: root.activePage === "playlists"
                    theme: theme
                    bridge: empBridge
                    onPlayMediaRequested: (u, t) => root.playMedia(u, t)
                }

                NetworkView {
                    anchors.fill: parent
                    visible: root.activePage === "network"
                    theme: theme
                    bridge: empBridge
                    onPlayStreamRequested: (u, t) => root.playMedia(u, t)
                }

                DocumentDecoderView {
                    anchors.fill: parent
                    visible: root.activePage === "document_decoder"
                    theme: theme
                    bridge: empBridge
                    onPlayDecodedMedia: (u, t) => root.playMedia(u, t)
                }

                ConversionStudioView {
                    anchors.fill: parent
                    visible: root.activePage === "conversion_studio"
                    theme: theme
                    bridge: empBridge
                }

                DiscoveryView {
                    anchors.fill: parent
                    visible: root.activePage === "discovery"
                    theme: theme
                    bridge: empBridge
                    onPlayMediaRequested: (u, t) => root.playMedia(u, t)
                }

                EnhancementStudioView {
                    anchors.fill: parent
                    visible: root.activePage === "enhancement_studio"
                    theme: theme
                    bridge: empBridge
                }

                EqualizerView {
                    anchors.fill: parent
                    visible: root.activePage === "equalizer"
                    theme: theme
                    bridge: empBridge
                }

                IntelligenceView {
                    anchors.fill: parent
                    visible: root.activePage === "intelligence"
                    theme: theme
                    bridge: empBridge
                }

                GpuControlCenterView {
                    anchors.fill: parent
                    visible: root.activePage === "gpu"
                    theme: theme
                    bridge: empBridge
                }

                SettingsView {
                    anchors.fill: parent
                    visible: root.activePage === "settings"
                    theme: theme
                    bridge: empBridge
                }
            }
        }
    }
}
