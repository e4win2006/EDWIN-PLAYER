import QtQuick

QtObject {
    id: theme

    property bool darkMode: true
    property color accentColor: "#38BDF8"        // Electric Blue / Cool Cyan
    property color secondaryAccent: "#A78BFA"    // Soft Violet
    property color activeGlow: "#22D3EE"         // Cyan Playback Illumination
    property bool transparencyEnabled: true
    property bool performanceMode: false
    property bool reducedMotion: false

    readonly property int animFast: reducedMotion ? 0 : 140
    readonly property int animNormal: reducedMotion ? 0 : 260
    readonly property int animSlow: reducedMotion ? 0 : 420

    readonly property int radiusSmall: 10
    readonly property int radiusMedium: 16
    readonly property int radiusLarge: 22
    readonly property int radiusPill: 999

    // Background Canvas
    readonly property color windowBg: darkMode ? "#07090E" : "#EEF2F8"
    readonly property color windowBgSecondary: darkMode ? "#0D121C" : "#E2E8F0"

    // 6 Liquid Glass Materials
    readonly property color primaryGlass: transparencyEnabled
        ? (darkMode ? "#CC121722" : "#D9FFFFFF")
        : (darkMode ? "#121722" : "#FFFFFF")

    readonly property color secondaryGlass: transparencyEnabled
        ? (darkMode ? "#99171E2C" : "#B8F8FAFC")
        : (darkMode ? "#171E2C" : "#F8FAFC")

    readonly property color deepGlass: transparencyEnabled
        ? (darkMode ? "#E6090C12" : "#EBFFFFFF")
        : (darkMode ? "#090C12" : "#FFFFFF")

    readonly property color frostedGlass: transparencyEnabled
        ? (darkMode ? "#B3101520" : "#CCF1F5F9")
        : (darkMode ? "#101520" : "#F1F5F9")

    readonly property color interactiveGlass: transparencyEnabled
        ? (darkMode ? "#40263248" : "#66FFFFFF")
        : (darkMode ? "#263248" : "#E2E8F0")

    readonly property color highlightGlass: Qt.rgba(accentColor.r, accentColor.g, accentColor.b, darkMode ? 0.22 : 0.16)

    // Specular & Rim Borders
    readonly property color specularBorder: darkMode ? "#38FFFFFF" : "#80FFFFFF"
    readonly property color subtleBorder: darkMode ? "#1FFFFFFF" : "#260F172A"
    readonly property color innerReflection: darkMode ? "#24FFFFFF" : "#70FFFFFF"

    // Typography Colors
    readonly property color textPrimary: darkMode ? "#F8FAFC" : "#0F172A"
    readonly property color textSecondary: darkMode ? "#94A3B8" : "#475569"
    readonly property color textMuted: darkMode ? "#64748B" : "#94A3B8"
    readonly property color successColor: "#34D399"
    readonly property color warningColor: "#FBBF24"
    readonly property color dangerColor: "#F87171"

    function materialColor(materialName) {
        switch (materialName) {
        case "primary": return primaryGlass
        case "secondary": return secondaryGlass
        case "deep": return deepGlass
        case "frosted": return frostedGlass
        case "interactive": return interactiveGlass
        case "highlight": return highlightGlass
        default: return secondaryGlass
        }
    }
}
