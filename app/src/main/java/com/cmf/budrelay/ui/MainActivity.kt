package com.cmf.budrelay.ui

import android.Manifest
import android.annotation.SuppressLint
import android.bluetooth.BluetoothDevice
import android.content.pm.PackageManager
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.*
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.foundation.BorderStroke
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import com.cmf.budrelay.protocol.CmfProtocol
import com.cmf.budrelay.ui.theme.*

class MainActivity : ComponentActivity() {
    private val viewModel: RelayViewModel by viewModels()

    private val permissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { results ->
        if (results.values.all { it }) {
            viewModel.scanPairedBuds()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        requestPermissions()
        setContent {
            BudRelayTheme {
                RelayScreen(viewModel)
            }
        }
    }

    private fun requestPermissions() {
        val needed = arrayOf(
            Manifest.permission.BLUETOOTH_CONNECT,
            Manifest.permission.BLUETOOTH_SCAN,
            Manifest.permission.RECORD_AUDIO,
            Manifest.permission.POST_NOTIFICATIONS
        ).filter {
            ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED
        }
        if (needed.isNotEmpty()) {
            permissionLauncher.launch(needed.toTypedArray())
        }
    }
}

@SuppressLint("MissingPermission")
@Composable
fun RelayScreen(viewModel: RelayViewModel) {
    val state by viewModel.uiState.collectAsState()

    Surface(
        modifier = Modifier.fillMaxSize(),
        color = NavyBlack
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .windowInsetsPadding(WindowInsets.systemBars)
        ) {
            StatusHeader(state, viewModel)
            HorizontalDivider(color = SlateOutline, thickness = 0.5.dp)

            if (state.budsState.connected) {
                SignalHub(
                    state = state,
                    onSwapRoles = { viewModel.swapRoles() },
                    modifier = Modifier
                        .fillMaxWidth()
                        .weight(1f)
                )
                HorizontalDivider(color = SlateOutline, thickness = 0.5.dp)
                NoiseControlPanel(state, viewModel)
                HorizontalDivider(color = SlateOutline, thickness = 0.5.dp)
                RelayPanel(state, viewModel)
            } else {
                DeviceList(state, viewModel)
            }
        }
    }
}

@SuppressLint("MissingPermission")
@Composable
fun StatusHeader(state: UiState, viewModel: RelayViewModel) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp, vertical = 14.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            "CMF BUD RELAY",
            fontSize = 15.sp,
            fontWeight = FontWeight.Normal,
            fontFamily = ShareTech,
            letterSpacing = 3.sp,
            color = Amber
        )
        Spacer(Modifier.weight(1f))

        if (state.budsState.connected) {
            ConnectionIndicator(connected = true)
            Spacer(Modifier.width(10.dp))
            TextButton(
                onClick = { viewModel.disconnectBuds() },
                contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp),
                colors = ButtonDefaults.textButtonColors(contentColor = TextSecondary)
            ) {
                Text("END", fontSize = 11.sp, letterSpacing = 1.sp)
            }
        } else {
            ConnectionIndicator(connected = false)
            Spacer(Modifier.width(10.dp))
            TextButton(
                onClick = { viewModel.scanPairedBuds() },
                contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp),
                colors = ButtonDefaults.textButtonColors(contentColor = TextSecondary)
            ) {
                Text("SCAN", fontSize = 11.sp, letterSpacing = 1.sp)
            }
        }
    }
}

@Composable
fun ConnectionIndicator(connected: Boolean) {
    val color = if (connected) SignalGreen else SignalRed
    val label = if (connected) "LINKED" else "STANDBY"

    val pulseAlpha = if (connected) {
        val transition = rememberInfiniteTransition(label = "pulse")
        transition.animateFloat(
            initialValue = 0.4f,
            targetValue = 1f,
            animationSpec = infiniteRepeatable(
                animation = tween(1200, easing = EaseInOut),
                repeatMode = RepeatMode.Reverse
            ),
            label = "pulseAlpha"
        ).value
    } else 1f

    Row(verticalAlignment = Alignment.CenterVertically) {
        Box(
            Modifier
                .size(6.dp)
                .background(color.copy(alpha = pulseAlpha), CircleShape)
        )
        Spacer(Modifier.width(6.dp))
        Text(label, fontSize = 11.sp, letterSpacing = 1.sp, color = color)
    }
}

@Composable
fun SignalHub(
    state: UiState,
    onSwapRoles: () -> Unit,
    modifier: Modifier = Modifier
) {
    val leftBattery = state.budsState.battery["left"]
    val rightBattery = state.budsState.battery["right"]
    val caseBattery = state.budsState.battery["case"]

    val signalProgress = if (state.relayActive) {
        val transition = rememberInfiniteTransition(label = "signal")
        transition.animateFloat(
            initialValue = 0f,
            targetValue = 1f,
            animationSpec = infiniteRepeatable(
                animation = tween(1800, easing = LinearEasing),
                repeatMode = RepeatMode.Restart
            ),
            label = "signalFlow"
        ).value
    } else 0f

    val lineColor = if (state.relayActive) Cyan else SlateOutline

    Column(
        modifier = modifier.padding(horizontal = 16.dp, vertical = 16.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Spacer(Modifier.weight(0.15f))

        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 8.dp),
            verticalAlignment = Alignment.Top
        ) {
            BudNode(
                side = "L",
                battery = leftBattery?.level,
                charging = leftBattery?.charging == true,
                role = state.leftRole,
                active = state.relayActive
            )

            SignalLine(
                color = lineColor,
                active = state.relayActive,
                progress = signalProgress,
                modifier = Modifier
                    .weight(1f)
                    .padding(top = 42.dp)
            )

            Box(modifier = Modifier.padding(top = 24.dp)) {
                RelayNode(active = state.relayActive, scoConnected = state.relayStats.scoConnected)
            }

            SignalLine(
                color = lineColor,
                active = state.relayActive,
                progress = signalProgress,
                modifier = Modifier
                    .weight(1f)
                    .padding(top = 42.dp)
            )

            BudNode(
                side = "R",
                battery = rightBattery?.level,
                charging = rightBattery?.charging == true,
                role = state.rightRole,
                active = state.relayActive
            )
        }

        Spacer(Modifier.height(20.dp))

        TextButton(
            onClick = onSwapRoles,
            colors = ButtonDefaults.textButtonColors(contentColor = TextSecondary)
        ) {
            Text("SWAP ROLES", fontSize = 11.sp, letterSpacing = 1.5.sp)
        }

        Spacer(Modifier.weight(0.1f))

        if (caseBattery != null) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier.padding(bottom = 4.dp)
            ) {
                Text("CASE", fontSize = 10.sp, letterSpacing = 1.sp, color = TextSecondary)
                Spacer(Modifier.width(8.dp))
                Text(
                    "${caseBattery.level}%",
                    fontSize = 13.sp,
                    fontWeight = FontWeight.Medium,
                    color = TextPrimary
                )
                if (caseBattery.charging) {
                    Spacer(Modifier.width(6.dp))
                    Text("CHG", fontSize = 9.sp, color = Amber, letterSpacing = 0.5.sp)
                }
            }
        }

        if (state.budsState.firmware.isNotEmpty()) {
            Text(
                "FW ${state.budsState.firmware}",
                fontSize = 10.sp,
                color = TextSecondary,
                letterSpacing = 0.5.sp,
                modifier = Modifier.padding(bottom = 4.dp)
            )
        }
    }
}

@Composable
fun SignalLine(
    color: Color,
    active: Boolean,
    progress: Float,
    modifier: Modifier = Modifier
) {
    Box(
        modifier = modifier
            .height(12.dp)
            .drawBehind {
                val lineY = size.height / 2
                drawLine(
                    color = color,
                    start = Offset(0f, lineY),
                    end = Offset(size.width, lineY),
                    strokeWidth = 2.dp.toPx(),
                    cap = StrokeCap.Round
                )
                if (active) {
                    for (i in 0..2) {
                        val x = ((progress + i * 0.33f) % 1f) * size.width
                        val alpha = 0.9f - ((progress + i * 0.33f) % 1f) * 0.5f
                        drawCircle(
                            color = Cyan.copy(alpha = alpha),
                            radius = 3.5.dp.toPx(),
                            center = Offset(x, lineY)
                        )
                    }
                }
            }
    )
}

@Composable
fun BudNode(
    side: String,
    battery: Int?,
    charging: Boolean,
    role: BudRole,
    active: Boolean
) {
    val roleColor = when (role) {
        BudRole.TRANSMITTER -> Amber
        BudRole.RECEIVER -> Cyan
    }
    val roleLabel = when (role) {
        BudRole.TRANSMITTER -> "TX"
        BudRole.RECEIVER -> "RX"
    }
    val roleDesc = when (role) {
        BudRole.TRANSMITTER -> "MIC"
        BudRole.RECEIVER -> "SPK"
    }

    val borderAlpha = if (active) 1f else 0.5f

    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Box(
            contentAlignment = Alignment.Center,
            modifier = Modifier
                .size(84.dp)
                .border(
                    width = 2.dp,
                    color = roleColor.copy(alpha = borderAlpha),
                    shape = CircleShape
                )
                .padding(2.dp)
                .clip(CircleShape)
                .background(DarkNavy)
        ) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Text(
                    side,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    color = TextSecondary,
                    letterSpacing = 1.sp
                )
                Text(
                    if (battery != null) "$battery" else "--",
                    fontSize = 24.sp,
                    fontWeight = FontWeight.Bold,
                    color = batteryColor(battery)
                )
                Text(
                    if (battery != null) "%" else "",
                    fontSize = 10.sp,
                    color = TextSecondary
                )
            }
        }

        Spacer(Modifier.height(8.dp))

        Text(
            roleLabel,
            fontSize = 14.sp,
            fontWeight = FontWeight.Normal,
            fontFamily = ShareTech,
            color = roleColor,
            letterSpacing = 2.sp
        )
        Text(
            roleDesc,
            fontSize = 9.sp,
            color = roleColor.copy(alpha = 0.6f),
            letterSpacing = 1.sp
        )

        if (charging) {
            Spacer(Modifier.height(4.dp))
            Text(
                "CHG",
                fontSize = 9.sp,
                color = Amber,
                letterSpacing = 0.5.sp
            )
        }
    }
}

@Composable
fun RelayNode(active: Boolean, scoConnected: Boolean) {
    val borderColor = when {
        active -> Cyan
        scoConnected -> Amber
        else -> SlateOutline
    }

    val glowAlpha = if (active) {
        val transition = rememberInfiniteTransition(label = "relayGlow")
        transition.animateFloat(
            initialValue = 0.15f,
            targetValue = 0.4f,
            animationSpec = infiniteRepeatable(
                animation = tween(1000, easing = EaseInOut),
                repeatMode = RepeatMode.Reverse
            ),
            label = "glowAlpha"
        ).value
    } else 0f

    Box(contentAlignment = Alignment.Center) {
        if (active) {
            Box(
                Modifier
                    .size(48.dp)
                    .background(Cyan.copy(alpha = glowAlpha), CircleShape)
            )
        }
        Box(
            contentAlignment = Alignment.Center,
            modifier = Modifier
                .size(36.dp)
                .border(1.5.dp, borderColor, CircleShape)
                .clip(CircleShape)
                .background(NavyBlack)
        ) {
            Text(
                if (active) "LIVE" else "OFF",
                fontSize = 8.sp,
                fontWeight = FontWeight.Bold,
                color = borderColor,
                letterSpacing = 1.sp
            )
        }
    }
}

@Composable
fun NoiseControlPanel(state: UiState, viewModel: RelayViewModel) {
    Column(modifier = Modifier.padding(horizontal = 20.dp, vertical = 14.dp)) {
        Text(
            "NOISE CONTROL",
            fontSize = 11.sp,
            fontFamily = ShareTech,
            letterSpacing = 2.sp,
            color = TextSecondary,
            modifier = Modifier.padding(bottom = 10.dp)
        )

        val modes = listOf(
            "OFF" to CmfProtocol.ANC_OFF,
            "TRANS" to CmfProtocol.ANC_TRANSPARENCY,
            "LOW" to CmfProtocol.ANC_NC_LOW,
            "MID" to CmfProtocol.ANC_NC_MID,
            "HIGH" to CmfProtocol.ANC_NC_HIGH,
            "ADAPT" to CmfProtocol.ANC_NC_ADAPTIVE
        )

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            modes.forEach { (label, wire) ->
                val selected = state.budsState.ancMode == wire
                Surface(
                    onClick = { viewModel.setAnc(wire) },
                    modifier = Modifier
                        .weight(1f)
                        .height(48.dp),
                    shape = RoundedCornerShape(6.dp),
                    color = if (selected) Amber.copy(alpha = 0.15f) else Color.Transparent,
                    border = BorderStroke(1.dp, if (selected) Amber else SlateOutline)
                ) {
                    Box(contentAlignment = Alignment.Center, modifier = Modifier.fillMaxSize()) {
                        Text(
                            label,
                            fontSize = 10.sp,
                            fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium,
                            color = if (selected) Amber else TextSecondary,
                            letterSpacing = 0.5.sp
                        )
                    }
                }
            }
        }

        Spacer(Modifier.height(12.dp))

        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                "LOW LATENCY",
                fontSize = 11.sp,
                fontFamily = ShareTech,
                letterSpacing = 2.sp,
                color = TextSecondary
            )
            Spacer(Modifier.weight(1f))
            Switch(
                checked = state.budsState.lowLatency,
                onCheckedChange = { viewModel.setLowLatency(it) },
                colors = SwitchDefaults.colors(
                    checkedThumbColor = NavyBlack,
                    checkedTrackColor = Amber,
                    uncheckedThumbColor = TextSecondary,
                    uncheckedTrackColor = NavySurface,
                    uncheckedBorderColor = SlateOutline
                )
            )
        }
    }
}

@Composable
fun RelayPanel(state: UiState, viewModel: RelayViewModel) {
    Column(
        modifier = Modifier.padding(horizontal = 20.dp, vertical = 16.dp)
    ) {
        Button(
            onClick = {
                if (state.relayActive) viewModel.stopRelay() else viewModel.startRelay()
            },
            modifier = Modifier
                .fillMaxWidth()
                .height(52.dp),
            shape = RoundedCornerShape(8.dp),
            colors = ButtonDefaults.buttonColors(
                containerColor = if (state.relayActive) SignalRed else Amber,
                contentColor = NavyBlack
            )
        ) {
            Text(
                if (state.relayActive) "STOP EAVESDROP" else "START EAVESDROP",
                fontSize = 15.sp,
                fontWeight = FontWeight.Normal,
                fontFamily = ShareTech,
                letterSpacing = 2.sp
            )
        }

        AnimatedVisibility(
            visible = state.relayActive,
            enter = fadeIn() + slideInVertically { it / 2 },
            exit = fadeOut() + slideOutVertically { it / 2 }
        ) {
            Column(modifier = Modifier.padding(top = 16.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        "VOLUME",
                        fontSize = 11.sp,
                        fontFamily = ShareTech,
                        letterSpacing = 2.sp,
                        color = TextSecondary
                    )
                    Slider(
                        value = state.volume,
                        onValueChange = { viewModel.setVolume(it) },
                        valueRange = 0f..2f,
                        modifier = Modifier
                            .weight(1f)
                            .padding(horizontal = 12.dp),
                        colors = SliderDefaults.colors(
                            thumbColor = Amber,
                            activeTrackColor = Amber,
                            inactiveTrackColor = SlateOutline
                        )
                    )
                    Text(
                        "${(state.volume * 100).toInt()}%",
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Medium,
                        color = TextPrimary
                    )
                }

                Spacer(Modifier.height(8.dp))

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceEvenly
                ) {
                    TelemetryItem(
                        label = "SCO",
                        value = if (state.relayStats.scoConnected) "ACTIVE" else "DOWN",
                        valueColor = if (state.relayStats.scoConnected) SignalGreen else SignalRed
                    )
                    TelemetryItem(
                        label = "BUFFER",
                        value = "${state.relayStats.bufferLevel}",
                        valueColor = Cyan
                    )
                    TelemetryItem(
                        label = "DROPPED",
                        value = "${state.relayStats.droppedFrames}",
                        valueColor = if (state.relayStats.droppedFrames > 0) Amber else TextPrimary
                    )
                }
            }
        }
    }
}

@Composable
fun TelemetryItem(label: String, value: String, valueColor: Color) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Text(
            label,
            fontSize = 9.sp,
            fontWeight = FontWeight.Bold,
            letterSpacing = 1.5.sp,
            color = TextSecondary
        )
        Spacer(Modifier.height(2.dp))
        Text(
            value,
            fontSize = 14.sp,
            fontWeight = FontWeight.Bold,
            color = valueColor,
            letterSpacing = 0.5.sp
        )
    }
}

@Composable
fun StandbyHud(modifier: Modifier = Modifier) {
    val scanPulse = rememberInfiniteTransition(label = "scanPulse")
    val scanAlpha = scanPulse.animateFloat(
        initialValue = 0.3f,
        targetValue = 0.8f,
        animationSpec = infiniteRepeatable(
            animation = tween(2000, easing = EaseInOut),
            repeatMode = RepeatMode.Reverse
        ),
        label = "scanAlpha"
    ).value

    Column(
        modifier = modifier.padding(horizontal = 16.dp, vertical = 16.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Spacer(Modifier.weight(0.15f))

        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 8.dp),
            verticalAlignment = Alignment.Top
        ) {
            Box(
                contentAlignment = Alignment.Center,
                modifier = Modifier
                    .size(84.dp)
                    .border(2.dp, SlateOutline.copy(alpha = 0.4f), CircleShape)
                    .padding(2.dp)
                    .clip(CircleShape)
                    .background(DarkNavy)
            ) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("L", fontSize = 11.sp, color = SlateOutline, letterSpacing = 1.sp)
                    Text("--", fontSize = 24.sp, color = SlateOutline)
                }
            }

            SignalLine(
                color = SlateOutline.copy(alpha = 0.3f),
                active = false,
                progress = 0f,
                modifier = Modifier.weight(1f).padding(top = 42.dp)
            )

            Box(modifier = Modifier.padding(top = 24.dp)) {
                Box(
                    contentAlignment = Alignment.Center,
                    modifier = Modifier
                        .size(36.dp)
                        .border(1.5.dp, SlateOutline.copy(alpha = 0.4f), CircleShape)
                        .clip(CircleShape)
                        .background(NavyBlack)
                ) {
                    Text("OFF", fontSize = 8.sp, color = SlateOutline, letterSpacing = 1.sp)
                }
            }

            SignalLine(
                color = SlateOutline.copy(alpha = 0.3f),
                active = false,
                progress = 0f,
                modifier = Modifier.weight(1f).padding(top = 42.dp)
            )

            Box(
                contentAlignment = Alignment.Center,
                modifier = Modifier
                    .size(84.dp)
                    .border(2.dp, SlateOutline.copy(alpha = 0.4f), CircleShape)
                    .padding(2.dp)
                    .clip(CircleShape)
                    .background(DarkNavy)
            ) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("R", fontSize = 11.sp, color = SlateOutline, letterSpacing = 1.sp)
                    Text("--", fontSize = 24.sp, color = SlateOutline)
                }
            }
        }

        Spacer(Modifier.height(24.dp))

        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                Modifier
                    .size(6.dp)
                    .background(Amber.copy(alpha = scanAlpha), CircleShape)
            )
            Spacer(Modifier.width(8.dp))
            Text(
                "SCANNING",
                fontSize = 11.sp,
                fontFamily = ShareTech,
                letterSpacing = 2.sp,
                color = Amber.copy(alpha = scanAlpha)
            )
        }

        Spacer(Modifier.height(8.dp))

        Text(
            "Pair CMF or Nothing earbuds via system settings",
            fontSize = 12.sp,
            color = TextSecondary,
            textAlign = TextAlign.Center
        )

        Spacer(Modifier.weight(0.3f))

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceEvenly
        ) {
            TelemetryItem(label = "BT", value = "READY", valueColor = TextSecondary)
            TelemetryItem(label = "SCO", value = "IDLE", valueColor = TextSecondary)
            TelemetryItem(label = "RELAY", value = "OFF", valueColor = TextSecondary)
        }

        Spacer(Modifier.weight(0.1f))
    }
}

@SuppressLint("MissingPermission")
@Composable
fun DeviceList(state: UiState, viewModel: RelayViewModel) {
    if (state.pairedBuds.isEmpty()) {
        StandbyHud(modifier = Modifier.fillMaxSize())
    } else {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(horizontal = 20.dp, vertical = 24.dp)
        ) {
            Text(
                "PAIRED DEVICES",
                fontSize = 11.sp,
                fontFamily = ShareTech,
                letterSpacing = 2.sp,
                color = TextSecondary,
                modifier = Modifier.padding(bottom = 16.dp)
            )
            state.pairedBuds.forEach { device ->
                DeviceRow(device) { viewModel.connectBuds(device) }
            }
            Spacer(Modifier.weight(1f))
        }
    }
}

@SuppressLint("MissingPermission")
@Composable
fun DeviceRow(device: BluetoothDevice, onClick: () -> Unit) {
    Surface(
        onClick = onClick,
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp),
        shape = RoundedCornerShape(8.dp),
        color = NavySurface
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 14.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(
                Modifier
                    .size(8.dp)
                    .background(Amber.copy(alpha = 0.6f), CircleShape)
            )
            Spacer(Modifier.width(12.dp))
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    device.name ?: "Unknown",
                    fontSize = 14.sp,
                    fontWeight = FontWeight.Medium,
                    color = TextPrimary
                )
                Text(
                    device.address,
                    fontSize = 11.sp,
                    color = TextSecondary,
                    letterSpacing = 0.5.sp
                )
            }
            Text(
                "CONNECT",
                fontSize = 11.sp,
                fontWeight = FontWeight.Bold,
                letterSpacing = 1.sp,
                color = Amber
            )
        }
    }
}

private fun batteryColor(level: Int?): Color = when {
    level == null -> TextSecondary
    level <= 15 -> SignalRed
    level <= 30 -> Amber
    else -> TextPrimary
}
