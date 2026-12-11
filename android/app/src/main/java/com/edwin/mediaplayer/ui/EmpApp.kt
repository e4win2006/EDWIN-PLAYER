package com.edwin.mediaplayer.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.edwin.mediaplayer.ui.theme.EmpGlassColors

@Composable
fun EmpApp(onEnterPip: () -> Unit) {
    var selectedTab by remember { mutableIntStateOf(0) }
    val tabs = listOf("Home", "Library", "Decoder", "Network")

    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(EmpGlassColors.WindowBg)
            .systemBarsPadding()
            .padding(16.dp)
    ) {
        Column(modifier = Modifier.fillMaxSize()) {
            // Top Glass Header
            Surface(
                shape = RoundedCornerShape(20.dp),
                color = EmpGlassColors.PrimaryGlass,
                border = BorderStroke(1.dp, EmpGlassColors.SpecularBorder),
                modifier = Modifier.fillMaxWidth()
            ) {
                Row(
                    modifier = Modifier.padding(16.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Column {
                        Text("EDWIN MEDIA PLAYER", color = EmpGlassColors.AccentCyan, style = MaterialTheme.typography.labelMedium)
                        Text("Beyond Playback. Beyond Formats.", color = EmpGlassColors.TextPrimary, style = MaterialTheme.typography.titleMedium)
                    }
                    FilledTonalButton(onClick = onEnterPip) {
                        Text("PiP")
                    }
                }
            }

            Spacer(Modifier.height(16.dp))

            // Main Content Surface
            Surface(
                shape = RoundedCornerShape(22.dp),
                color = EmpGlassColors.SecondaryGlass,
                border = BorderStroke(1.dp, EmpGlassColors.SpecularBorder),
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f)
            ) {
                Box(modifier = Modifier.padding(20.dp)) {
                    when (selectedTab) {
                        0 -> Text("Now Playing & Continue Watching (Media3 ExoPlayer)", color = EmpGlassColors.TextPrimary)
                        1 -> Text("Device Audio & Video Library", color = EmpGlassColors.TextPrimary)
                        2 -> Text("Document Media Decoder: Open TXT/PDF to extract Base64/Hex media", color = EmpGlassColors.TextPrimary)
                        else -> Text("Network Streams: HLS, MPEG-DASH, RTSP", color = EmpGlassColors.TextPrimary)
                    }
                }
            }

            Spacer(Modifier.height(12.dp))

            // Floating Liquid Glass Bottom Navigation
            Surface(
                shape = RoundedCornerShape(24.dp),
                color = EmpGlassColors.PrimaryGlass,
                border = BorderStroke(1.dp, EmpGlassColors.SpecularBorder),
                modifier = Modifier.fillMaxWidth()
            ) {
                NavigationBar(containerColor = androidx.compose.ui.graphics.Color.Transparent) {
                    tabs.forEachIndexed { idx, label ->
                        NavigationBarItem(
                            selected = selectedTab == idx,
                            onClick = { selectedTab = idx },
                            icon = { Text(label.take(1)) },
                            label = { Text(label) }
                        )
                    }
                }
            }
        }
    }
}
