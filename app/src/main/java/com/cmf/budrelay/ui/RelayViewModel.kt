package com.cmf.budrelay.ui

import android.annotation.SuppressLint
import android.app.Application
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.ServiceConnection
import android.os.IBinder
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.cmf.budrelay.audio.AudioRelay
import com.cmf.budrelay.audio.RelayStats
import com.cmf.budrelay.protocol.BudsConnection
import com.cmf.budrelay.protocol.BudsState
import com.cmf.budrelay.protocol.CmfProtocol
import com.cmf.budrelay.service.RelayService
import kotlinx.coroutines.flow.*
import kotlinx.coroutines.launch

enum class BudRole { TRANSMITTER, RECEIVER }

data class UiState(
    val pairedBuds: List<BluetoothDevice> = emptyList(),
    val budsState: BudsState = BudsState(),
    val relayStats: RelayStats = RelayStats(),
    val relayActive: Boolean = false,
    val leftRole: BudRole = BudRole.TRANSMITTER,
    val rightRole: BudRole = BudRole.RECEIVER,
    val volume: Float = 1.0f,
    val error: String? = null
)

@SuppressLint("MissingPermission")
class RelayViewModel(application: Application) : AndroidViewModel(application) {
    private val btManager = application.getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager
    private val btAdapter: BluetoothAdapter? = btManager.adapter

    private var budsConnection: BudsConnection? = null
    private var relayService: RelayService? = null
    private var serviceBound = false

    private val _uiState = MutableStateFlow(UiState())
    val uiState: StateFlow<UiState> = _uiState.asStateFlow()

    private val serviceConnection = object : ServiceConnection {
        override fun onServiceConnected(name: ComponentName?, binder: IBinder?) {
            relayService = (binder as RelayService.LocalBinder).getService()
            serviceBound = true
            relayService?.audioRelay?.stats?.let { statsFlow ->
                viewModelScope.launch {
                    statsFlow.collect { stats ->
                        _uiState.update { it.copy(relayStats = stats) }
                    }
                }
            }
        }

        override fun onServiceDisconnected(name: ComponentName?) {
            relayService = null
            serviceBound = false
        }
    }

    init {
        scanPairedBuds()
    }

    fun scanPairedBuds() {
        val adapter = btAdapter ?: return
        val paired = adapter.bondedDevices
            .filter { device ->
                val name = device.name ?: ""
                name.contains("CMF", ignoreCase = true) ||
                    name.contains("Nothing", ignoreCase = true)
            }
            .toList()
        _uiState.update { it.copy(pairedBuds = paired) }
    }

    fun connectBuds(device: BluetoothDevice) {
        budsConnection?.disconnect()

        val conn = BudsConnection(device, viewModelScope)
        budsConnection = conn

        viewModelScope.launch {
            conn.state.collect { state ->
                _uiState.update { it.copy(budsState = state) }
            }
        }

        conn.connect()
    }

    fun disconnectBuds() {
        budsConnection?.disconnect()
        budsConnection = null
        _uiState.update { it.copy(budsState = BudsState()) }
    }

    fun swapRoles() {
        _uiState.update {
            it.copy(
                leftRole = if (it.leftRole == BudRole.TRANSMITTER) BudRole.RECEIVER else BudRole.TRANSMITTER,
                rightRole = if (it.rightRole == BudRole.TRANSMITTER) BudRole.RECEIVER else BudRole.TRANSMITTER
            )
        }
    }

    fun setVolume(vol: Float) {
        _uiState.update { it.copy(volume = vol) }
        relayService?.audioRelay?.volume = vol
    }

    fun startRelay() {
        val ctx = getApplication<Application>()
        val intent = Intent(ctx, RelayService::class.java)
        ctx.startForegroundService(intent)
        ctx.bindService(intent, serviceConnection, Context.BIND_AUTO_CREATE)
        _uiState.update { it.copy(relayActive = true) }
    }

    fun stopRelay() {
        val ctx = getApplication<Application>()
        val stopIntent = Intent(ctx, RelayService::class.java).apply {
            action = RelayService.ACTION_STOP
        }
        ctx.startService(stopIntent)
        if (serviceBound) {
            ctx.unbindService(serviceConnection)
            serviceBound = false
        }
        relayService = null
        _uiState.update { it.copy(relayActive = false, relayStats = RelayStats()) }
    }

    fun setAnc(wireValue: Int) {
        viewModelScope.launch {
            budsConnection?.setAnc(wireValue)
        }
    }

    fun setLowLatency(enabled: Boolean) {
        viewModelScope.launch {
            budsConnection?.setLowLatency(enabled)
        }
    }

    override fun onCleared() {
        stopRelay()
        budsConnection?.disconnect()
        super.onCleared()
    }
}
