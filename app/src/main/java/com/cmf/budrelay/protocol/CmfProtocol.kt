package com.cmf.budrelay.protocol

import java.util.UUID

object CmfProtocol {
    val SPP_UUID: UUID = UUID.fromString("aeac4a03-dff5-498f-843a-34487cf133eb")

    const val SOF: Byte = 0x55
    const val CTRL_LO: Byte = 0x60
    const val CTRL_HI: Byte = 0x01
    const val HEADER_LEN = 8
    const val CRC_LEN = 2
    const val SEQ_MIN = 1
    const val SEQ_MAX = 249

    // Request commands
    const val CMD_BATTERY_READ = 0xC007
    const val CMD_ANC_READ = 0xC01E
    const val CMD_ANC_SET = 0xF00F
    const val CMD_LISTENING_MODE_READ = 0xC050
    const val CMD_LISTENING_MODE_SET = 0xF01D
    const val CMD_CUSTOM_EQ_READ = 0xC044
    const val CMD_CUSTOM_EQ_SET = 0xF041
    const val CMD_BASS_READ = 0xC04E
    const val CMD_BASS_SET = 0xF051
    const val CMD_LATENCY_READ = 0xC041
    const val CMD_LATENCY_SET = 0xF040
    const val CMD_FIRMWARE_READ = 0xC042
    const val CMD_RING_SET = 0xF002
    const val CMD_GESTURES_READ = 0xC018
    const val CMD_IN_EAR_READ = 0xC00E

    // Response / push commands
    const val PUSH_BATTERY = 0xE001
    const val PUSH_BATTERY_ALT = 0x4007
    const val PUSH_STATUS = 0xE002
    const val PUSH_STATUS_ALT = 0x6002
    const val PUSH_ANC = 0xE003
    const val PUSH_ANC_ALT = 0x6003
    const val PUSH_ANC_RESP = 0x401E
    const val PUSH_LISTENING_MODE_RESP = 0x4050
    const val PUSH_CUSTOM_EQ_RESP = 0x4044
    const val PUSH_BASS_RESP = 0x404E
    const val PUSH_LATENCY_RESP = 0x4041
    const val PUSH_FIRMWARE_RESP = 0x4042
    const val PUSH_GESTURES_RESP = 0x4018
    const val PUSH_IN_EAR_RESP = 0x400E

    // ANC wire values
    const val ANC_OFF = 0x05
    const val ANC_TRANSPARENCY = 0x07
    const val ANC_NC_LOW = 0x03
    const val ANC_NC_MID = 0x02
    const val ANC_NC_HIGH = 0x01
    const val ANC_NC_ADAPTIVE = 0x04

    // Battery device IDs
    const val DEVICE_LEFT = 0x02
    const val DEVICE_RIGHT = 0x03
    const val DEVICE_CASE = 0x04

    fun crc16Modbus(data: ByteArray, offset: Int = 0, length: Int = data.size): Int {
        var crc = 0xFFFF
        for (i in offset until offset + length) {
            crc = crc xor (data[i].toInt() and 0xFF)
            repeat(8) {
                crc = if (crc and 1 != 0) (crc shr 1) xor 0xA001 else crc shr 1
            }
        }
        return crc
    }

    fun buildFrame(cmd: Int, payload: ByteArray = byteArrayOf(), seq: Int = 1): ByteArray {
        val header = byteArrayOf(
            SOF,
            CTRL_LO,
            CTRL_HI,
            (cmd and 0xFF).toByte(),
            ((cmd shr 8) and 0xFF).toByte(),
            payload.size.toByte(),
            0x00,
            (seq and 0xFF).toByte()
        )
        val body = header + payload
        val crc = crc16Modbus(body)
        return body + byteArrayOf((crc and 0xFF).toByte(), ((crc shr 8) and 0xFF).toByte())
    }

    fun buildAncSet(wireValue: Int): ByteArray =
        byteArrayOf(0x01, (wireValue and 0xFF).toByte(), 0x00)

    fun buildRingSet(device: Int, on: Boolean): ByteArray =
        byteArrayOf((device and 0xFF).toByte(), if (on) 0x01 else 0x00)

    fun buildLatencySet(enabled: Boolean): ByteArray =
        byteArrayOf(if (enabled) 0x01 else 0x02, 0x00)
}
