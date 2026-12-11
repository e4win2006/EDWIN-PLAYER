import QtQuick
import QtQuick.Layouts

GlassPanel {
    id: toolbar
    required property var theme
    property string nowPlayingTitle: "Ready to Play"
    property string nowPlayingSub: "Edwin Media Player • Beyond Playback. Beyond Formats."
    property bool isPlaying: false

    signal searchSubmitted(string query)
    signal toggleThemeRequested()
    signal openPlayerRequested()
    signal openSettingsRequested()

    material: "primary"
    cornerRadius: theme.radiusLarge

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 16
        anchors.rightMargin: 16
        spacing: 14

        // Global Search & Edwin Intelligence Bar
        Rectangle {
            Layout.preferredWidth: 320
            Layout.fillWidth: true
            Layout.maximumWidth: 420
            height: 36
            radius: toolbar.theme.radiusPill
            color: toolbar.theme.interactiveGlass
            border.width: 1
            border.color: searchInput.activeFocus ? toolbar.theme.accentColor : toolbar.theme.specularBorder

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 12
                anchors.rightMargin: 10
                spacing: 8

                Text {
                    text: "✦"
                    color: toolbar.theme.accentColor
                    font.pixelSize: 13
                }
                TextInput {
                    id: searchInput
                    Layout.fillWidth: true
                    color: toolbar.theme.textPrimary
                    font.pixelSize: 13
                    clip: true
                    selectByMouse: true
                    verticalAlignment: TextInput.AlignVCenter
                    onAccepted: toolbar.searchSubmitted(text)

                    Text {
                        visible: !searchInput.text
                        text: "Search library or ask Edwin Intelligence..."
                        color: toolbar.theme.textMuted
                        font.pixelSize: 12
                        anchors.verticalCenter: parent.verticalCenter
                    }
                }
            }
        }

        // Current Media Status Pill
        Rectangle {
            Layout.preferredWidth: 260
            height: 36
            radius: toolbar.theme.radiusPill
            color: toolbar.isPlaying ? toolbar.theme.highlightGlass : toolbar.theme.secondaryGlass
            border.width: 1
            border.color: toolbar.isPlaying ? toolbar.theme.activeGlow : toolbar.theme.subtleBorder

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 12
                anchors.rightMargin: 12
                spacing: 8

                Rectangle {
                    width: 8; height: 8; radius: 4
                    color: toolbar.isPlaying ? toolbar.theme.activeGlow : toolbar.theme.textMuted
                }
                Column {
                    Layout.fillWidth: true
                    Text {
                        width: parent.width
                        text: toolbar.nowPlayingTitle
                        color: toolbar.theme.textPrimary
                        font.pixelSize: 12
                        font.weight: Font.DemiBold
                        elide: Text.ElideRight
                    }
                    Text {
                        width: parent.width
                        text: toolbar.nowPlayingSub
                        color: toolbar.theme.textSecondary
                        font.pixelSize: 10
                        elide: Text.ElideRight
                    }
                }
            }

            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: toolbar.openPlayerRequested()
            }
        }

        // Theme Toggle
        GlassButton {
            theme: toolbar.theme
            implicitWidth: 40
            implicitHeight: 34
            cornerRadius: 12
            iconText: toolbar.theme.darkMode ? "☀" : "☾"
            onClicked: toolbar.toggleThemeRequested()
        }

        // Preferences
        GlassButton {
            theme: toolbar.theme
            implicitWidth: 40
            implicitHeight: 34
            cornerRadius: 12
            iconText: "⚙"
            onClicked: toolbar.openSettingsRequested()
        }
    }
}
