import QtQuick
import QtQuick.Layouts

GlassPanel {
    id: sidebar
    required property var theme
    property string currentPage: "home"
    signal navigate(string pageId)
    signal openFileRequested()

    material: "frosted"
    cornerRadius: theme.radiusLarge
    luminousBorder: true

    readonly property var navItems: [
        { id: "home", label: "Home", icon: "⌂" },
        { id: "library", label: "Library", icon: "▤" },
        { id: "discovery", label: "Discovery", icon: "✦" },
        { id: "music", label: "Music", icon: "♫" },
        { id: "videos", label: "Videos", icon: "▶" },
        { id: "playlists", label: "Playlists", icon: "☰" },
        { id: "network", label: "Network", icon: "◎" },
        { id: "document_decoder", label: "Doc Decoder", icon: "◈" },
        { id: "conversion_studio", label: "Studio", icon: "⚙" },
        { id: "enhancement_studio", label: "Enhance", icon: "❖" },
        { id: "equalizer", label: "Equalizer", icon: "ılı" },
        { id: "intelligence", label: "EAI Center", icon: "✦" },
        { id: "gpu", label: "GPU Center", icon: "⚡" },
        { id: "settings", label: "Settings", icon: "⌘" }
    ]

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 8

        // Brand Header
        RowLayout {
            Layout.fillWidth: true
            Layout.bottomMargin: 6
            spacing: 10

            Rectangle {
                width: 34; height: 34; radius: 10
                gradient: Gradient {
                    GradientStop { position: 0.0; color: sidebar.theme.accentColor }
                    GradientStop { position: 1.0; color: sidebar.theme.secondaryAccent }
                }
                Text {
                    anchors.centerIn: parent
                    text: "E"
                    color: "#061018"
                    font.pixelSize: 18
                    font.bold: true
                }
            }

            Column {
                Layout.fillWidth: true
                Text {
                    text: "EDWIN"
                    color: sidebar.theme.textPrimary
                    font.pixelSize: 14
                    font.bold: true
                    font.letterSpacing: 1.4
                }
                Text {
                    text: "MEDIA PLAYER"
                    color: sidebar.theme.textSecondary
                    font.pixelSize: 9
                    font.letterSpacing: 1.2
                }
            }
        }

        GlassButton {
            Layout.fillWidth: true
            theme: sidebar.theme
            primary: true
            iconText: "+"
            text: "Open Media"
            onClicked: sidebar.openFileRequested()
        }

        Item { height: 4 }

        // Navigation Items
        ListView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: sidebar.navItems
            spacing: 4
            clip: true

            delegate: Rectangle {
                required property var modelData
                width: ListView.view.width
                height: 38
                radius: sidebar.theme.radiusSmall
                property bool isSelected: sidebar.currentPage === modelData.id

                color: isSelected
                    ? sidebar.theme.highlightGlass
                    : (navMouse.containsMouse ? Qt.rgba(1, 1, 1, 0.06) : "transparent")
                border.width: isSelected ? 1 : 0
                border.color: isSelected ? Qt.rgba(sidebar.theme.accentColor.r, sidebar.theme.accentColor.g, sidebar.theme.accentColor.b, 0.45) : "transparent"

                Behavior on color { ColorAnimation { duration: sidebar.theme.animFast } }

                // Animated left accent pill
                Rectangle {
                    visible: isSelected
                    width: 3; height: 18; radius: 2
                    anchors.left: parent.left
                    anchors.leftMargin: 4
                    anchors.verticalCenter: parent.verticalCenter
                    color: sidebar.theme.accentColor
                }

                Row {
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    spacing: 10
                    Text {
                        text: modelData.icon
                        color: isSelected ? sidebar.theme.accentColor : sidebar.theme.textSecondary
                        font.pixelSize: 14
                        anchors.verticalCenter: parent.verticalCenter
                        width: 18
                        horizontalAlignment: Text.AlignHCenter
                    }
                    Text {
                        text: modelData.label
                        color: isSelected ? sidebar.theme.textPrimary : sidebar.theme.textSecondary
                        font.pixelSize: 13
                        font.weight: isSelected ? Font.DemiBold : Font.Normal
                        anchors.verticalCenter: parent.verticalCenter
                    }
                }

                MouseArea {
                    id: navMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sidebar.navigate(modelData.id)
                }
            }
        }

        // Offline Privacy Badge
        Rectangle {
            Layout.fillWidth: true
            height: 30
            radius: 10
            color: Qt.rgba(0.2, 0.82, 0.6, 0.10)
            border.width: 1
            border.color: Qt.rgba(0.2, 0.82, 0.6, 0.28)
            Row {
                anchors.centerIn: parent
                spacing: 6
                Rectangle {
                    width: 7; height: 7; radius: 4
                    color: sidebar.theme.successColor
                    anchors.verticalCenter: parent.verticalCenter
                }
                Text {
                    text: "Offline-First • Private"
                    color: sidebar.theme.successColor
                    font.pixelSize: 11
                    font.weight: Font.Medium
                    anchors.verticalCenter: parent.verticalCenter
                }
            }
        }
    }
}
