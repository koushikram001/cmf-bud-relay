package com.cmf.budrelay.protocol

data class BatteryInfo(val level: Int, val charging: Boolean)

object PayloadParser {
    private val batteryDeviceIds = mapOf(
        0x02 to "left",
        0x03 to "right",
        0x04 to "case",
        0x06 to "stereo"
    )

    fun parseBattery(payload: ByteArray): Map<String, BatteryInfo> {
        if (payload.isEmpty()) return emptyMap()
        val count = payload[0].toInt() and 0xFF
        val result = mutableMapOf<String, BatteryInfo>()
        for (i in 0 until count) {
            val base = 1 + i * 2
            if (base + 1 >= payload.size) break
            val key = batteryDeviceIds[payload[base].toInt() and 0xFF] ?: continue
            val raw = payload[base + 1].toInt() and 0xFF
            result[key] = BatteryInfo(level = raw and 0x7F, charging = raw and 0x80 != 0)
        }
        return result
    }

    fun parseAnc(payload: ByteArray): Int {
        if (payload.size >= 6 && (payload[0].toInt() and 0xFF) == 0x02) {
            return payload[4].toInt() and 0xFF
        }
        return if (payload.size > 1) payload[1].toInt() and 0xFF else 0
    }

    fun parseFirmware(payload: ByteArray): String =
        String(payload, Charsets.US_ASCII).trim('\u0000').trim()

    fun parseLatency(payload: ByteArray): Boolean =
        payload.isNotEmpty() && (payload[0].toInt() and 0xFF) == 0x01

    fun ancModeName(wireValue: Int): String = when (wireValue) {
        CmfProtocol.ANC_OFF -> "Off"
        CmfProtocol.ANC_TRANSPARENCY -> "Transparency"
        CmfProtocol.ANC_NC_LOW -> "NC Low"
        CmfProtocol.ANC_NC_MID -> "NC Mid"
        CmfProtocol.ANC_NC_HIGH -> "NC High"
        CmfProtocol.ANC_NC_ADAPTIVE -> "NC Adaptive"
        else -> "Unknown ($wireValue)"
    }
}
