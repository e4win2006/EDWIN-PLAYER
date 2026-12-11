import QtQuick

Rectangle {
    id: btn

    property var theme: null
    property string text: ""
    property string iconText: ""
    property bool primary: false
    property bool active: false
    property int cornerRadius: theme ? theme.radiusMedium : 14
    property int fontSize: 13
    signal clicked()

    implicitWidth: Math.max(96, row.implicitWidth + 28)
    implicitHeight: 38
    radius: cornerRadius

    color: {
        if (primary) {
            return mouseArea.containsMouse
                ? Qt.lighter(theme.accentColor, 1.12)
                : theme.accentColor
        }
        if (active) return theme.highlightGlass
        return mouseArea.containsMouse
            ? Qt.rgba(theme.textPrimary.r, theme.textPrimary.g, theme.textPrimary.b, 0.14)
            : theme.interactiveGlass
    }

    border.width: 1
    border.color: primary
        ? "#66FFFFFF"
        : (active ? theme.accentColor : theme.specularBorder)

    scale: mouseArea.pressed ? 0.96 : 1.0
    Behavior on scale {
        NumberAnimation { duration: theme ? theme.animFast : 120; easing.type: Easing.OutCubic }
    }
    Behavior on color {
        ColorAnimation { duration: theme ? theme.animFast : 120 }
    }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 7

        Text {
            visible: btn.iconText.length > 0
            text: btn.iconText
            color: btn.primary ? "#071018" : (btn.active ? btn.theme.accentColor : btn.theme.textPrimary)
            font.pixelSize: btn.fontSize + 1
            font.bold: true
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            visible: btn.text.length > 0
            text: btn.text
            color: btn.primary ? "#071018" : btn.theme.textPrimary
            font.pixelSize: btn.fontSize
            font.weight: btn.primary || btn.active ? Font.DemiBold : Font.Medium
            anchors.verticalCenter: parent.verticalCenter
        }
    }

    MouseArea {
        id: mouseArea
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: btn.clicked()
    }
}
