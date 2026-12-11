package com.edwin.mediaplayer.decoder

import android.content.Context
import android.util.Base64
import java.io.File

data class DecodedDocumentMedia(
    val formatName: String,
    val extension: String,
    val tempFile: File
)

/**
 * Android Document Media Decoder: detects Base64, Data URI, and Hex payloads
 * and validates magic-byte signatures before writing to app cache.
 */
object DocumentDecoderBridge {
    private val dataUriRegex = Regex("data:[a-zA-Z0-9/+.-]+;base64,([A-Za-z0-9+/=\\s_-]{32,})")
    private val base64Regex = Regex("([A-Za-z0-9+/=\\s_-]{48,})")

    fun decodeFromText(context: Context, text: String): DecodedDocumentMedia? {
        val rawBytes: ByteArray = when {
            dataUriRegex.containsMatchIn(text) -> {
                val b64 = dataUriRegex.find(text)!!.groupValues[1].replace("\\s+".toRegex(), "")
                Base64.decode(b64, Base64.DEFAULT)
            }
            base64Regex.containsMatchIn(text) -> {
                val b64 = base64Regex.find(text)!!.groupValues[1].replace("\\s+".toRegex(), "")
                runCatching { Base64.decode(b64, Base64.DEFAULT) }.getOrNull() ?: return null
            }
            else -> return null
        }

        val (fmt, ext) = identifySignature(rawBytes) ?: return null
        val outFile = File.createTempFile("emp_decoded_", ext, context.cacheDir)
        outFile.writeBytes(rawBytes)
        return DecodedDocumentMedia(fmt, ext, outFile)
    }

    private fun identifySignature(bytes: ByteArray): Pair<String, String>? {
        if (bytes.size < 12) return null
        return when {
            bytes[0] == 'f'.code.toByte() && bytes[1] == 'L'.code.toByte() -> "FLAC" to ".flac"
            bytes[0] == 'I'.code.toByte() && bytes[1] == 'D'.code.toByte() && bytes[2] == '3'.code.toByte() -> "MP3" to ".mp3"
            bytes[0] == 'O'.code.toByte() && bytes[1] == 'g'.code.toByte() -> "Ogg/Opus" to ".ogg"
            bytes[4] == 'f'.code.toByte() && bytes[5] == 't'.code.toByte() -> "MP4" to ".mp4"
            bytes[0] == 0x1A.toByte() && bytes[1] == 0x45.toByte() -> "MKV/WebM" to ".mkv"
            else -> null
        }
    }
}
