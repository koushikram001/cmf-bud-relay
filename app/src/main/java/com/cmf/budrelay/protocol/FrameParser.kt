package com.cmf.budrelay.protocol

data class ParsedFrame(val cmd: Int, val payload: ByteArray)

class FrameParser {
    private val buffer = mutableListOf<Byte>()

    private val controlPairs = setOf(
        Pair(0x60.toByte(), 0x01.toByte()),
        Pair(0x20.toByte(), 0x00.toByte())
    )

    fun feed(data: ByteArray): List<ParsedFrame> {
        buffer.addAll(data.toList())
        val frames = mutableListOf<ParsedFrame>()

        while (true) {
            val start = buffer.indexOf(CmfProtocol.SOF)
            if (start < 0) {
                buffer.clear()
                break
            }
            if (start > 0) {
                buffer.subList(0, start).clear()
            }
            if (buffer.size < CmfProtocol.HEADER_LEN) break

            val ctrl = Pair(buffer[1], buffer[2])
            if (ctrl !in controlPairs) {
                buffer.removeAt(0)
                continue
            }

            val payloadLen = buffer[5].toInt() and 0xFF
            val totalLen = CmfProtocol.HEADER_LEN + payloadLen + CmfProtocol.CRC_LEN
            if (buffer.size < totalLen) break

            val cmd = (buffer[3].toInt() and 0xFF) or ((buffer[4].toInt() and 0xFF) shl 8)
            val payload = ByteArray(payloadLen) { buffer[CmfProtocol.HEADER_LEN + it] }
            frames.add(ParsedFrame(cmd, payload))
            buffer.subList(0, totalLen).clear()
        }

        return frames
    }

    fun reset() {
        buffer.clear()
    }
}
