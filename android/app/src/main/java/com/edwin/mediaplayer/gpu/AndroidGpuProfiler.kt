package com.edwin.mediaplayer.gpu

import android.media.MediaCodecInfo
import android.media.MediaCodecList
import android.os.Build

data class AndroidCodecProfile(
    val name: String,
    val isEncoder: Boolean,
    val isHardwareAccelerated: Boolean,
    val supportedTypes: List<String>
)

/**
 * Edwin GPU Intelligence (EGI) — Android MediaCodec hardware decoder/encoder profiler.
 */
object AndroidGpuProfiler {
    fun listHardwareVideoCodecs(): List<AndroidCodecProfile> {
        val list = MediaCodecList(MediaCodecList.REGULAR_CODECS)
        return list.codecInfos.mapNotNull { info ->
            val videoTypes = info.supportedTypes.filter { it.startsWith("video/") }
            if (videoTypes.isEmpty()) return@mapNotNull null

            val isHw = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                info.isHardwareAccelerated
            } else {
                !info.name.startsWith("OMX.google.") && !info.name.startsWith("c2.android.")
            }

            if (!isHw) return@mapNotNull null
            AndroidCodecProfile(
                name = info.name,
                isEncoder = info.isEncoder,
                isHardwareAccelerated = true,
                supportedTypes = videoTypes
            )
        }
    }
}
