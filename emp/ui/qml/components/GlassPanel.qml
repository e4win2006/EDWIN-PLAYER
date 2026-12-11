import QtQuick
import QtQuick.Effects

Item {
    id: root

    property var theme: null
    property string material: "secondary"   // primary | secondary | deep | frosted | interactive | highlight
    property int cornerRadius: theme ? theme.radiusLarge : 20
    property bool showShadow: true
    property bool luminousBorder: false
    property real glassOpacity: 1.0
    default property alias contentData: contentHolder.data

    Rectangle {
        id: glassBody
        anchors.fill: parent
        radius: root.cornerRadius
        opacity: root.glassOpacity
        color: root.theme ? root.theme.materialColor(root.material) : "#99171E2C"
        border.width: 1
        border.color: root.luminousBorder && root.theme
            ? Qt.rgba(root.theme.accentColor.r, root.theme.accentColor.g, root.theme.accentColor.b, 0.55)
            : (root.theme ? root.theme.specularBorder : "#38FFFFFF")

        // Subtle top-edge specular light refraction
        Rectangle {
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.topMargin: 1
            anchors.leftMargin: root.cornerRadius * 0.6
            anchors.rightMargin: root.cornerRadius * 0.6
            height: 1
            radius: 1
            color: root.theme ? root.theme.innerReflection : "#24FFFFFF"
        }

        // Subtle vertical glass sheen gradient
        Rectangle {
            anchors.fill: parent
            radius: root.cornerRadius
            gradient: Gradient {
                GradientStop { position: 0.0; color: "#14FFFFFF" }
                GradientStop { position: 0.45; color: "#03FFFFFF" }
                GradientStop { position: 1.0; color: "#08000000" }
            }
        }

        layer.enabled: Boolean(root.showShadow && root.theme && !root.theme.performanceMode)
        layer.effect: MultiEffect {
            shadowEnabled: true
            shadowColor: "#55000000"
            shadowBlur: 0.55
            shadowVerticalOffset: 8
        }
    }

    Item {
        id: contentHolder
        anchors.fill: parent
    }
}
