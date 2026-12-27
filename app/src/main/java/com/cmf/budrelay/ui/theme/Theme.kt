package com.cmf.budrelay.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import com.cmf.budrelay.R

val NavyBlack = Color(0xFF0B0F19)
val DarkNavy = Color(0xFF131A2B)
val NavySurface = Color(0xFF1A2236)
val SlateOutline = Color(0xFF263045)

val Amber = Color(0xFFD4A023)
val AmberDim = Color(0xFF6B5012)
val Cyan = Color(0xFF22D3EE)
val CyanDim = Color(0xFF0E7490)
val SignalRed = Color(0xFFF87171)
val SignalGreen = Color(0xFF10B981)

val TextPrimary = Color(0xFFE2E8F0)
val TextSecondary = Color(0xFF8294A7)

val ShareTech = FontFamily(Font(R.font.share_tech, FontWeight.Normal))

private val BudRelayTypography = Typography().let { base ->
    base.copy(
        displayLarge = base.displayLarge.copy(fontFamily = ShareTech),
        displayMedium = base.displayMedium.copy(fontFamily = ShareTech),
        displaySmall = base.displaySmall.copy(fontFamily = ShareTech),
        headlineLarge = base.headlineLarge.copy(fontFamily = ShareTech),
        headlineMedium = base.headlineMedium.copy(fontFamily = ShareTech),
        headlineSmall = base.headlineSmall.copy(fontFamily = ShareTech),
        titleLarge = base.titleLarge.copy(fontFamily = ShareTech),
        titleMedium = base.titleMedium.copy(fontFamily = ShareTech),
        titleSmall = base.titleSmall.copy(fontFamily = ShareTech),
    )
}

private val BudRelayColors = darkColorScheme(
    primary = Amber,
    onPrimary = NavyBlack,
    primaryContainer = AmberDim,
    onPrimaryContainer = Amber,
    secondary = Cyan,
    onSecondary = NavyBlack,
    secondaryContainer = CyanDim,
    onSecondaryContainer = Cyan,
    background = NavyBlack,
    onBackground = TextPrimary,
    surface = DarkNavy,
    onSurface = TextPrimary,
    surfaceVariant = NavySurface,
    onSurfaceVariant = TextSecondary,
    outline = SlateOutline,
    outlineVariant = SlateOutline,
    error = SignalRed,
    onError = NavyBlack,
)

@Composable
fun BudRelayTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = BudRelayColors,
        typography = BudRelayTypography,
        content = content
    )
}
