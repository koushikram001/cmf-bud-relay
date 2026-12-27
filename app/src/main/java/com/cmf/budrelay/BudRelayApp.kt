package com.cmf.budrelay

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager

class BudRelayApp : Application() {
    companion object {
        const val CHANNEL_ID = "bud_relay_service"
    }

    override fun onCreate() {
        super.onCreate()
        val channel = NotificationChannel(
            CHANNEL_ID,
            "Audio Relay",
            NotificationManager.IMPORTANCE_LOW
        ).apply {
            description = "Shows when audio relay is active"
        }
        getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
    }
}
