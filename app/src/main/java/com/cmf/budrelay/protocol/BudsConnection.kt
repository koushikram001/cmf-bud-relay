package com.cmf.budrelay.protocol

import android.annotation.SuppressLint
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothSocket
import android.util.Log
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream

data class BudsState(
    val connected: Boolean = false,
    val battery: Map<String, BatteryInfo> = emptyMap(),
    val ancMode: Int = CmfProtocol.ANC_OFF,
    val firmware: String = "",
    val lowLatency: Boolean = false
)

@SuppressLint("MissingPermission")
class BudsConnection(
    private val device: BluetoothDevice,
    private val scope: CoroutineScope
) {
    companion object {
        private const val TAG = "BudsConnection"
        private const val WRITE_PACING_MS = 30L
        private const val READ_BUFFER_SIZE = 1024
    }

    private var socket: BluetoothSocket? = null
    private var inputStream: InputStream? = null
    private var outputStream: OutputStream? = null
    private var readJob: Job? = null
    private var seq = 0

    private val parser = FrameParser()

    private val _state = MutableStateFlow(BudsState())
    val state: StateFlow<BudsState> = _state

    private val _frames = MutableSharedFlow<ParsedFrame>(extraBufferCapacity = 64)
    val frames: SharedFlow<ParsedFrame> = _frames

    val deviceName: String get() = device.name ?: device.address
    val deviceAddress: String get() = device.address

    fun connect() {
        scope.launch(Dispatchers.IO) {
            try {
                val btSocket = device.createRfcommSocketToServiceRecord(CmfProtocol.SPP_UUID)
                btSocket.connect()
                socket = btSocket
                inputStream = btSocket.inputStream
                outputStream = btSocket.outputStream
                _state.value = _state.value.copy(connected = true)
                Log.i(TAG, "Connected to ${device.name}")
                startReading()
                initDevice()
            } catch (e: IOException) {
                Log.e(TAG, "Connection failed: ${e.message}")
                _state.value = _state.value.copy(connected = false)
            }
        }
    }

    fun disconnect() {
        readJob?.cancel()
        try {
            socket?.close()
        } catch (_: IOException) {}
        socket = null
        inputStream = null
        outputStream = null
        parser.reset()
        _state.value = BudsState()
    }

    private fun startReading() {
        readJob = scope.launch(Dispatchers.IO) {
            val buffer = ByteArray(READ_BUFFER_SIZE)
            try {
                while (isActive) {
                    val bytesRead = inputStream?.read(buffer) ?: break
                    if (bytesRead <= 0) break
                    val data = buffer.copyOf(bytesRead)
                    val frames = parser.feed(data)
                    for (frame in frames) {
                        dispatch(frame)
                        _frames.emit(frame)
                    }
                }
            } catch (e: IOException) {
                if (isActive) Log.w(TAG, "Read loop ended: ${e.message}")
            } finally {
                _state.value = _state.value.copy(connected = false)
            }
        }
    }

    private fun dispatch(frame: ParsedFrame) {
        when (frame.cmd) {
            CmfProtocol.PUSH_BATTERY, CmfProtocol.PUSH_BATTERY_ALT -> {
                val battery = PayloadParser.parseBattery(frame.payload)
                _state.value = _state.value.copy(battery = battery)
            }
            CmfProtocol.PUSH_ANC, CmfProtocol.PUSH_ANC_ALT, CmfProtocol.PUSH_ANC_RESP -> {
                val anc = PayloadParser.parseAnc(frame.payload)
                _state.value = _state.value.copy(ancMode = anc)
            }
            CmfProtocol.PUSH_FIRMWARE_RESP -> {
                val fw = PayloadParser.parseFirmware(frame.payload)
                _state.value = _state.value.copy(firmware = fw)
            }
            CmfProtocol.PUSH_LATENCY_RESP -> {
                val lat = PayloadParser.parseLatency(frame.payload)
                _state.value = _state.value.copy(lowLatency = lat)
            }
            CmfProtocol.PUSH_STATUS, CmfProtocol.PUSH_STATUS_ALT -> {
                scope.launch { sendCommand(CmfProtocol.CMD_BATTERY_READ) }
            }
        }
    }

    private fun nextSeq(): Int {
        seq = if (seq >= CmfProtocol.SEQ_MAX) CmfProtocol.SEQ_MIN else seq + 1
        return seq
    }

    suspend fun sendCommand(cmd: Int, payload: ByteArray = byteArrayOf()) {
        withContext(Dispatchers.IO) {
            try {
                val frame = CmfProtocol.buildFrame(cmd, payload, nextSeq())
                outputStream?.write(frame)
                outputStream?.flush()
                delay(WRITE_PACING_MS)
            } catch (e: IOException) {
                Log.e(TAG, "Write failed: ${e.message}")
                _state.value = _state.value.copy(connected = false)
            }
        }
    }

    private suspend fun initDevice() {
        sendCommand(CmfProtocol.CMD_BATTERY_READ)
        delay(100)
        sendCommand(CmfProtocol.CMD_FIRMWARE_READ)
        delay(100)
        sendCommand(CmfProtocol.CMD_ANC_READ)
        delay(100)
        sendCommand(CmfProtocol.CMD_LATENCY_READ)
    }

    suspend fun setAnc(wireValue: Int) {
        sendCommand(CmfProtocol.CMD_ANC_SET, CmfProtocol.buildAncSet(wireValue))
        delay(250)
        sendCommand(CmfProtocol.CMD_ANC_READ)
    }

    suspend fun setLowLatency(enabled: Boolean) {
        sendCommand(CmfProtocol.CMD_LATENCY_SET, CmfProtocol.buildLatencySet(enabled))
        delay(250)
        sendCommand(CmfProtocol.CMD_LATENCY_READ)
    }

    suspend fun ring(device: Int, on: Boolean) {
        sendCommand(CmfProtocol.CMD_RING_SET, CmfProtocol.buildRingSet(device, on))
    }
}
