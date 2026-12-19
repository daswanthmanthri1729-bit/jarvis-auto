package com.ultron.voice

import android.app.ActivityManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.media.AudioManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer

/**
 * "Always listen": waits for the wake word while the Ultron app is closed, like Siri.
 *
 * A foreground service (Android requires the permanent "Ultron is listening" notification
 * for a microphone in the background). It hears one sentence at a time with the phone's
 * recognizer. When the sentence starts with the wake word, it keeps the rest as the
 * command and opens the app, which answers it like anything said in the app.
 * While the app is on screen the app's own microphone is in charge, so this waits.
 */
class WakeService : Service() {
    companion object {
        const val PREFS = "ultron.wake"
        private const val CHANNEL = "ultron-wake"
        private const val LISTENING_ID = 41
        private const val HEARD_ID = 42
        @Volatile var running = false

        /** The command after the wake word, " " for the wake word alone, null if not called. */
        fun command(said: String, name: String): String? {
            val names = listOf(name.trim(), "ultron").filter { it.isNotEmpty() }.joinToString("|") { Regex.escape(it) }
            val m = Regex("^\\W*(?:hey |hi |ok |okay )?(?:$names)\\b[\\s,.!?]*(.*)$", RegexOption.IGNORE_CASE)
                .find(said.trim()) ?: return null
            return m.groupValues[1].trim().ifEmpty { " " }
        }
    }

    private val main = Handler(Looper.getMainLooper())
    private var recognizer: SpeechRecognizer? = null
    private var muted = false

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val n = note("Ultron is listening", "Say your wake word. Tap to open Ultron.")
        if (Build.VERSION.SDK_INT >= 29) startForeground(LISTENING_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE)
        else startForeground(LISTENING_ID, n)
        if (!running) {
            running = true
            main.post { listen() }
        }
        return START_STICKY
    }

    override fun onDestroy() {
        running = false
        main.removeCallbacksAndMessages(null)
        recognizer?.destroy()
        recognizer = null
        beep(true)
        super.onDestroy()
    }

    private fun prefs() = getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    private fun appOnScreen(): Boolean {
        val me = ActivityManager.RunningAppProcessInfo()
        ActivityManager.getMyMemoryState(me)
        return me.importance == ActivityManager.RunningAppProcessInfo.IMPORTANCE_FOREGROUND
    }

    private fun later(ms: Long) {
        main.postDelayed({ listen() }, ms)
    }

    // shortcut: mutes the media stream to hide the recognizer's beep, only while no music
    // plays; on phones whose beep uses another stream it is still heard.
    private fun beep(on: Boolean) {
        val audio = getSystemService(Context.AUDIO_SERVICE) as AudioManager
        if (!on && !muted && !audio.isMusicActive) {
            audio.adjustStreamVolume(AudioManager.STREAM_MUSIC, AudioManager.ADJUST_MUTE, 0)
            muted = true
        } else if (on && muted) {
            audio.adjustStreamVolume(AudioManager.STREAM_MUSIC, AudioManager.ADJUST_UNMUTE, 0)
            muted = false
        }
    }

    private fun listen() {
        if (!running) return
        if (appOnScreen()) return later(1500)
        if (!SpeechRecognizer.isRecognitionAvailable(this)) return stopSelf()
        val r = recognizer ?: SpeechRecognizer.createSpeechRecognizer(this).also { recognizer = it }
        r.setRecognitionListener(object : RecognitionListener {
            override fun onResults(results: Bundle) {
                beep(true)
                heard(results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull().orEmpty())
            }
            override fun onError(error: Int) {
                beep(true)
                // silence and no-match are normal; give a busy recognizer a moment
                later(if (error == SpeechRecognizer.ERROR_RECOGNIZER_BUSY || error == SpeechRecognizer.ERROR_CLIENT) 2000 else 250)
            }
            override fun onReadyForSpeech(params: Bundle?) {}
            override fun onBeginningOfSpeech() {}
            override fun onRmsChanged(rmsdB: Float) {}
            override fun onBufferReceived(buffer: ByteArray?) {}
            override fun onEndOfSpeech() {}
            override fun onPartialResults(partialResults: Bundle?) {}
            override fun onEvent(eventType: Int, params: Bundle?) {}
        })
        beep(false)
        r.startListening(
            Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE, prefs().getString("lang", "en-IN"))
                .putExtra(RecognizerIntent.EXTRA_CALLING_PACKAGE, packageName)
        )
    }

    private fun heard(said: String) {
        val cmd = command(said, prefs().getString("name", "Ultron") ?: "Ultron") ?: return later(250)
        prefs().edit().putString("pending", cmd).apply()
        val open = packageManager.getLaunchIntentForPackage(packageName)
            ?.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)
        // Android lets a background app open its screen only in some cases (e.g. message alerts
        // or phone control turned on); the notification is the way in when it doesn't.
        try { open?.let { startActivity(it) } } catch (_: Exception) {}
        val tap = if (cmd.isBlank()) "Tap to talk to Ultron." else "Tap to answer: $cmd"
        (getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager).notify(HEARD_ID, note("Ultron heard you", tap))
        later(4000)
    }

    private fun note(title: String, text: String): Notification {
        val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        val open = packageManager.getLaunchIntentForPackage(packageName) ?: Intent()
        val tap = PendingIntent.getActivity(this, 0, open, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val b = if (Build.VERSION.SDK_INT >= 26) {
            nm.createNotificationChannel(NotificationChannel(CHANNEL, "Ultron listening", NotificationManager.IMPORTANCE_LOW))
            Notification.Builder(this, CHANNEL)
        } else @Suppress("DEPRECATION") Notification.Builder(this)
        return b.setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setContentTitle(title)
            .setContentText(text)
            .setContentIntent(tap)
            .setOngoing(title == "Ultron is listening")
            .build()
    }
}
