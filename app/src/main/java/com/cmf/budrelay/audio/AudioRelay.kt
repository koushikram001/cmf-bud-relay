package com.cmf.budrelay.audio

import android.annotation.SuppressLint
import android.content.Context
import android.media.*
import android.util.Log
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import java.util.concurrent.atomic.AtomicBoolean

data class RelayStats(
    val active: Boolean = false,
    val scoConnected: Boolean = false,
    val bufferLevel: Int = 0,
    val droppedFrames: Long = 0
)

@SuppressLint("MissingPermission")
class AudioRelay(private val context: Context) {
    companion object {
        private const val TAG = "AudioRelay"
        private const val SAMPLE_RATE = 16000
        private const val CHANNEL_IN = AudioFormat.CHANNEL_IN_MONO
        private const val CHANNEL_OUT = AudioFormat.CHANNEL_OUT_MONO
        private const val ENCODING = AudioFormat.ENCODING_PCM_16BIT
        private const val BUFFER_SIZE_FACTOR = 4
    }

    private val audioManager = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager
    private var recorder: AudioRecord? = null
    private var player: AudioTrack? = null
    private var relayJob: Job? = null
    private val running = AtomicBoolean(false)

    private val _stats = MutableStateFlow(RelayStats())
    val stats: StateFlow<RelayStats> = _stats

    var volume: Float = 1.0f
        set(value) {
            field = value.coerceIn(0f, 2f)
            player?.setVolume(field)
        }

    fun start(scope: CoroutineScope) {
        if (running.getAndSet(true)) return

        relayJob = scope.launch(Dispatchers.IO) {
            try {
                startSco()
                delay(1500) // give SCO time to establish
                startAudioPipeline()
            } catch (e: Exception) {
                Log.e(TAG, "Relay failed: ${e.message}", e)
            } finally {
                cleanup()
            }
        }
    }

    fun stop() {
        running.set(false)
        relayJob?.cancel()
        cleanup()
    }

    @Suppress("DEPRECATION")
    private fun startSco() {
        audioManager.mode = AudioManager.MODE_IN_COMMUNICATION
        audioManager.startBluetoothSco()
        audioManager.isBluetoothScoOn = true
        _stats.value = _stats.value.copy(scoConnected = true)
        Log.i(TAG, "SCO started")
    }

    @Suppress("DEPRECATION")
    private fun stopSco() {
        try {
            audioManager.isBluetoothScoOn = false
            audioManager.stopBluetoothSco()
            audioManager.mode = AudioManager.MODE_NORMAL
        } catch (e: Exception) {
            Log.w(TAG, "SCO stop error: ${e.message}")
        }
        _stats.value = _stats.value.copy(scoConnected = false)
    }

    private fun startAudioPipeline() {
        val minRecordBuf = AudioRecord.getMinBufferSize(SAMPLE_RATE, CHANNEL_IN, ENCODING)
        val minPlayBuf = AudioTrack.getMinBufferSize(SAMPLE_RATE, CHANNEL_OUT, ENCODING)

        if (minRecordBuf == AudioRecord.ERROR_BAD_VALUE || minPlayBuf == AudioTrack.ERROR_BAD_VALUE) {
            Log.e(TAG, "Invalid buffer sizes")
            return
        }

        val recordBufSize = minRecordBuf * BUFFER_SIZE_FACTOR
        val playBufSize = minPlayBuf * BUFFER_SIZE_FACTOR

        recorder = AudioRecord.Builder()
            .setAudioSource(MediaRecorder.AudioSource.VOICE_COMMUNICATION)
            .setAudioFormat(
                AudioFormat.Builder()
                    .setSampleRate(SAMPLE_RATE)
                    .setChannelMask(CHANNEL_IN)
                    .setEncoding(ENCODING)
                    .build()
            )
            .setBufferSizeInBytes(recordBufSize)
            .build()

        player = AudioTrack.Builder()
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_MEDIA)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                    .build()
            )
            .setAudioFormat(
                AudioFormat.Builder()
                    .setSampleRate(SAMPLE_RATE)
                    .setChannelMask(CHANNEL_OUT)
                    .setEncoding(ENCODING)
                    .build()
            )
            .setBufferSizeInBytes(playBufSize)
            .setTransferMode(AudioTrack.MODE_STREAM)
            .build()

        recorder?.startRecording()
        player?.play()
        player?.setVolume(volume)

        _stats.value = _stats.value.copy(active = true)
        Log.i(TAG, "Audio pipeline started (record=$recordBufSize, play=$playBufSize)")

        val buffer = ShortArray(minRecordBuf / 2)
        var droppedFrames = 0L

        while (running.get()) {
            val read = recorder?.read(buffer, 0, buffer.size) ?: break
            if (read > 0) {
                val written = player?.write(buffer, 0, read) ?: break
                if (written < read) droppedFrames++
                _stats.value = _stats.value.copy(
                    bufferLevel = read,
                    droppedFrames = droppedFrames
                )
            } else if (read < 0) {
                Log.w(TAG, "AudioRecord read error: $read")
                break
            }
        }
    }

    private fun cleanup() {
        running.set(false)
        try {
            recorder?.stop()
            recorder?.release()
        } catch (_: Exception) {}
        recorder = null

        try {
            player?.stop()
            player?.release()
        } catch (_: Exception) {}
        player = null

        stopSco()
        _stats.value = RelayStats()
    }
}
