package com.edwin.mediaplayer.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

object EmpGlassColors {
    val WindowBg = Color(0xFF07090E)
    val PrimaryGlass = Color(0xCC121722)
    val SecondaryGlass = Color(0x99171E2C)
    val AccentCyan = Color(0xFF38BDF8)
    val SecondaryViolet = Color(0xFFA78BFA)
    val SpecularBorder = Color(0x38FFFFFF)
    val TextPrimary = Color(0xFFF8FAFC)
    val TextSecondary = Color(0xFF94A3B8)
}

private val EmpDarkScheme = darkColorScheme(
    primary = EmpGlassColors.AccentCyan,
    secondary = EmpGlassColors.SecondaryViolet,
    background = EmpGlassColors.WindowBg,
    surface = EmpGlassColors.PrimaryGlass,
    onPrimary = Color(0xFF071018),
    onBackground = EmpGlassColors.TextPrimary,
    onSurface = EmpGlassColors.TextPrimary
)

@Composable
fun LiquidGlassTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = EmpDarkScheme,
        content = content
    )
}
