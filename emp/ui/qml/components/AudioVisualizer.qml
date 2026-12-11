import QtQuick

Item {
    id: vis
    required property var theme
    property bool playing: false
    property int barCount: 28

    Row {
        anchors.centerIn: parent
        spacing: 4
        height: parent.height

        Repeater {
            model: vis.barCount
            delegate: Rectangle {
                required property int index
                width: 4
                radius: 2
                anchors.bottom: parent.bottom
                height: vis.playing ? targetH : 6
                color: index % 2 === 0 ? vis.theme.accentColor : vis.theme.secondaryAccent
                opacity: vis.playing ? 0.88 : 0.3

                property real targetH: 10 + ((index * 17) % 36)

                Behavior on height {
                    NumberAnimation { duration: vis.theme.reducedMotion ? 0 : 180; easing.type: Easing.InOutQuad }
                }

                Timer {
                    interval: 160 + (index % 5) * 35
                    running: vis.playing && !vis.theme.reducedMotion
                    repeat: true
                    onTriggered: parent.targetH = 8 + Math.floor(Math.random() * Math.max(16, vis.height - 10))
                }
            }
        }
    }
}
