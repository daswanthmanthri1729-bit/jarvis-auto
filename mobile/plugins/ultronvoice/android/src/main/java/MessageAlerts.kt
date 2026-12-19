package com.ultron.voice

import android.app.Notification
import android.content.Context
import android.provider.Telephony
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import android.speech.tts.TextToSpeech
import java.net.HttpURLConnection
import java.net.URL
import java.util.Locale
import kotlin.concurrent.thread

/**
 * Says who a new WhatsApp, SMS or missed call is from ("Sir, a WhatsApp message from
 * Mom"), on the phone and, when linked, on the PC. Never the message itself.
 * Runs only after you turn on notification access for Ultron in Android settings.
 */
class MessageAlerts : NotificationListenerService() {
    companion object {
        const val PREFS = "ultron_link"
    }

    private var tts: TextToSpeech? = null
    private val lastSaid = HashMap<String, Long>()

    override fun onListenerConnected() {
        tts = TextToSpeech(this) { if (it == TextToSpeech.SUCCESS) tts?.language = Locale.getDefault() }
    }

    override fun onDestroy() {
        tts?.shutdown()
        super.onDestroy()
    }

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        val n = sbn.notification
        if (n.flags and Notification.FLAG_GROUP_SUMMARY != 0) return // "3 new messages" summary
        val sender = n.extras.getCharSequence(Notification.EXTRA_TITLE)?.toString()?.trim() ?: return
        val sms = Telephony.Sms.getDefaultSmsPackage(this)
        val kind = when {
            sbn.packageName == "com.whatsapp" || sbn.packageName == "com.whatsapp.w4b" -> "whatsapp"
            sbn.packageName == sms -> "sms"
            n.category == "missed_call" -> "call"
            else -> return
        }
        if (sender.isEmpty() || sender.equals("WhatsApp", true)) return
        val key = "$kind:$sender"
        val now = System.currentTimeMillis()
        if (now - (lastSaid[key] ?: 0L) < 60_000) return // one alert a minute per sender
        lastSaid[key] = now
        val what = mapOf("whatsapp" to "a WhatsApp message", "sms" to "a text message", "call" to "a missed call")[kind]
        tts?.speak("Sir, $what from $sender.", TextToSpeech.QUEUE_ADD, null, key)
        tellPc(kind, sender)
    }

    private fun tellPc(kind: String, sender: String) {
        val prefs = getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val address = prefs.getString("address", "") ?: ""
        val key = prefs.getString("key", "") ?: ""
        if (address.isEmpty() || key.isEmpty()) return
        thread {
            try {
                val c = URL("$address/v1/ultron/notify").openConnection() as HttpURLConnection
                c.requestMethod = "POST"
                c.connectTimeout = 4000
                c.readTimeout = 4000
                c.doOutput = true
                c.setRequestProperty("Content-Type", "application/json")
                c.setRequestProperty("X-Ultron-Phone", key)
                val body = org.json.JSONObject().put("kind", kind).put("from", sender).toString()
                c.outputStream.use { it.write(body.toByteArray()) }
                c.responseCode
                c.disconnect()
            } catch (_: Exception) {
                // PC off or out of reach: the phone already said it
            }
        }
    }
}
