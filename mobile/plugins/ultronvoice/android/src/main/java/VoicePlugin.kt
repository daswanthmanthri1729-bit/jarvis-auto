package com.ultron.voice

import android.Manifest
import android.app.Activity
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.ContactsContract
import android.provider.Settings
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.telephony.SmsManager
import app.tauri.PermissionState
import app.tauri.annotation.Command
import app.tauri.annotation.InvokeArg
import app.tauri.annotation.Permission
import app.tauri.annotation.PermissionCallback
import app.tauri.annotation.TauriPlugin
import app.tauri.plugin.Invoke
import app.tauri.plugin.JSArray
import app.tauri.plugin.JSObject
import app.tauri.plugin.Plugin
import java.util.Locale

@InvokeArg
class LangArgs {
    var lang: String = "en-IN"
}

@InvokeArg
class SpeakArgs {
    var text: String = ""
    var lang: String = "en-IN"
}

@InvokeArg
class SendArgs {
    var number: String = ""
    var message: String = ""
}

@InvokeArg
class LinkArgs {
    var address: String = ""
    var key: String = ""
}

@InvokeArg
class ControlArgs {
    var op: String = ""
    var n: Int = 0
    var text: String = ""
}

@InvokeArg
class WakeArgs {
    var op: String = ""
    var name: String = ""
    var lang: String = ""
}

@InvokeArg
class AlertArgs {
    var open: Boolean = false
}

/**
 * Ultron on the phone: hears you (Android's recognizer), talks (Android's text to
 * speech), and calls, texts and opens WhatsApp. The page asks for your yes before it
 * calls any of call / sms / whatsapp.
 */
@TauriPlugin(
    permissions = [
        Permission(strings = [Manifest.permission.RECORD_AUDIO], alias = "microphone"),
        Permission(strings = [Manifest.permission.CALL_PHONE], alias = "phone"),
        Permission(strings = [Manifest.permission.SEND_SMS], alias = "sms"),
        Permission(strings = [Manifest.permission.READ_CONTACTS], alias = "contacts"),
        Permission(strings = [Manifest.permission.POST_NOTIFICATIONS], alias = "notifications"),
    ]
)
class VoicePlugin(private val activity: Activity) : Plugin(activity) {
    private var recognizer: SpeechRecognizer? = null
    private var tts: TextToSpeech? = null
    private var ttsReady = false
    private val waiting = HashMap<String, Invoke>()

    override fun load(webView: android.webkit.WebView) {
        super.load(webView)
        tts = TextToSpeech(activity) { ttsReady = it == TextToSpeech.SUCCESS }
        tts?.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
            override fun onStart(id: String) {}
            override fun onDone(id: String) { waiting.remove(id)?.resolve() }
            @Deprecated("Deprecated in Java")
            override fun onError(id: String) { waiting.remove(id)?.resolve() }
        })
    }

    private fun granted(alias: String) = getPermissionState(alias) == PermissionState.GRANTED

    // ---------------------------------------------------------------- hearing
    @Command
    fun listen(invoke: Invoke) {
        if (!granted("microphone")) {
            requestPermissionForAlias("microphone", invoke, "afterMic")
            return
        }
        val lang = invoke.parseArgs(LangArgs::class.java).lang
        activity.runOnUiThread {
            if (!SpeechRecognizer.isRecognitionAvailable(activity)) {
                invoke.reject("This phone has no speech recognizer. Install the Google app.")
                return@runOnUiThread
            }
            recognizer?.destroy()
            val r = SpeechRecognizer.createSpeechRecognizer(activity)
            recognizer = r
            var answered = false
            fun answer(text: String) {
                if (answered) return
                answered = true
                invoke.resolve(JSObject().put("text", text))
            }
            r.setRecognitionListener(object : RecognitionListener {
                override fun onResults(results: Bundle) {
                    val all = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                    answer(all?.firstOrNull() ?: "")
                }
                override fun onError(error: Int) = answer("") // silence or no match
                override fun onReadyForSpeech(params: Bundle?) {}
                override fun onBeginningOfSpeech() {}
                override fun onRmsChanged(rmsdB: Float) {}
                override fun onBufferReceived(buffer: ByteArray?) {}
                override fun onEndOfSpeech() {}
                override fun onPartialResults(partialResults: Bundle?) {}
                override fun onEvent(eventType: Int, params: Bundle?) {}
            })
            val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE, lang)
                // answer sooner after you stop talking (some recognizers ignore these)
                .putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 700L)
                .putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, 500L)
            r.startListening(intent)
        }
    }

    @PermissionCallback
    private fun afterMic(invoke: Invoke) {
        if (granted("microphone")) listen(invoke) else invoke.reject("Microphone permission is needed to hear you.")
    }

    // ---------------------------------------------------------------- speaking
    @Command
    fun speak(invoke: Invoke) {
        val args = invoke.parseArgs(SpeakArgs::class.java)
        val engine = tts
        if (engine == null || !ttsReady || args.text.isBlank()) {
            invoke.resolve()
            return
        }
        engine.language = Locale.forLanguageTag(args.lang)
        val id = "u" + System.nanoTime()
        waiting[id] = invoke // resolved when the sentence has been spoken
        engine.speak(args.text, TextToSpeech.QUEUE_ADD, null, id)
    }

    @Command
    fun stop(invoke: Invoke) {
        tts?.stop()
        waiting.values.forEach { it.resolve() }
        waiting.clear()
        activity.runOnUiThread { recognizer?.cancel() }
        invoke.resolve()
    }

    // ---------------------------------------------------------- calls and texts
    @Command
    fun call(invoke: Invoke) {
        if (!granted("phone")) {
            requestPermissionForAlias("phone", invoke, "afterPhone")
            return
        }
        val number = invoke.parseArgs(SendArgs::class.java).number
        activity.startActivity(Intent(Intent.ACTION_CALL, Uri.parse("tel:" + Uri.encode(number))))
        invoke.resolve(JSObject().put("said", "Calling."))
    }

    @PermissionCallback
    private fun afterPhone(invoke: Invoke) {
        if (granted("phone")) {
            call(invoke)
        } else { // no permission: open the dialer with the number, you press call
            val number = invoke.parseArgs(SendArgs::class.java).number
            activity.startActivity(Intent(Intent.ACTION_DIAL, Uri.parse("tel:" + Uri.encode(number))))
            invoke.resolve(JSObject().put("said", "I opened the dialer. Press call."))
        }
    }

    @Command
    fun sms(invoke: Invoke) {
        if (!granted("sms")) {
            requestPermissionForAlias("sms", invoke, "afterSms")
            return
        }
        val args = invoke.parseArgs(SendArgs::class.java)
        val manager = if (Build.VERSION.SDK_INT >= 31) activity.getSystemService(SmsManager::class.java)
        else @Suppress("DEPRECATION") SmsManager.getDefault()
        manager.sendMultipartTextMessage(args.number, null, manager.divideMessage(args.message), null, null)
        invoke.resolve(JSObject().put("said", "Text sent."))
    }

    @PermissionCallback
    private fun afterSms(invoke: Invoke) {
        if (granted("sms")) {
            sms(invoke)
        } else { // no permission: open Messages with the text filled in
            val args = invoke.parseArgs(SendArgs::class.java)
            activity.startActivity(
                Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:" + Uri.encode(args.number)))
                    .putExtra("sms_body", args.message)
            )
            invoke.resolve(JSObject().put("said", "I opened Messages with your text. Press send."))
        }
    }

    @Command
    fun whatsapp(invoke: Invoke) {
        val args = invoke.parseArgs(SendArgs::class.java)
        val number = args.number.filter { it.isDigit() }
        val uri = Uri.parse("https://wa.me/$number?text=" + Uri.encode(args.message))
        val intent = Intent(Intent.ACTION_VIEW, uri)
        // WhatsApp, or WhatsApp Business if that's the one installed.
        val pkg = listOf("com.whatsapp", "com.whatsapp.w4b").firstOrNull {
            intent.setPackage(it).resolveActivity(activity.packageManager) != null
        }
        if (pkg == null) {
            invoke.reject("WhatsApp isn't installed on this phone.")
            return
        }
        activity.startActivity(intent.setPackage(pkg))
        // Android lets no app press WhatsApp's send button for you.
        invoke.resolve(JSObject().put("said", "Your message is typed in WhatsApp. Press send."))
    }

    // ---------------------------------------------------------------- contacts
    @Command
    fun contacts(invoke: Invoke) {
        if (!granted("contacts")) {
            requestPermissionForAlias("contacts", invoke, "afterContacts")
            return
        }
        val list = JSArray()
        val cols = arrayOf(
            ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME,
            ContactsContract.CommonDataKinds.Phone.NUMBER,
        )
        activity.contentResolver.query(
            ContactsContract.CommonDataKinds.Phone.CONTENT_URI, cols, null, null, null
        )?.use { c ->
            while (c.moveToNext()) {
                val name = c.getString(0) ?: continue
                val number = c.getString(1) ?: continue
                list.put(JSObject().put("name", name).put("number", number))
            }
        }
        invoke.resolve(JSObject().put("contacts", list))
    }

    @PermissionCallback
    private fun afterContacts(invoke: Invoke) {
        if (granted("contacts")) contacts(invoke)
        else invoke.resolve(JSObject().put("contacts", JSArray()))
    }

    // ------------------------------------------------------- new-message alerts
    /** Where to report new messages: the PC's address and pairing key (from Settings > Phone). */
    @Command
    fun setLink(invoke: Invoke) {
        val args = invoke.parseArgs(LinkArgs::class.java)
        activity.getSharedPreferences(MessageAlerts.PREFS, Context.MODE_PRIVATE).edit()
            .putString("address", args.address.trimEnd('/'))
            .putString("key", args.key)
            .apply()
        invoke.resolve()
    }

    private fun alertsOn(): Boolean {
        val me = ComponentName(activity, MessageAlerts::class.java).flattenToString()
        return Settings.Secure.getString(activity.contentResolver, "enabled_notification_listeners")?.contains(me) == true
    }

    private fun perms(): JSObject {
        val out = JSObject()
        listOf("microphone", "phone", "sms", "contacts").forEach { out.put(it, granted(it)) }
        out.put("notifications", Build.VERSION.SDK_INT < 33 || granted("notifications"))
        return out.put("alerts", alertsOn()).put("phoneControl", PhoneControl.instance != null).put("always", WakeService.running)
    }

    @PermissionCallback
    private fun afterGrant(invoke: Invoke) = invoke.resolve(perms())

    /** Is notification access on? With open=true, opens the Android screen to turn it on. */
    @Command
    fun alerts(invoke: Invoke) {
        val open = invoke.parseArgs(AlertArgs::class.java).open
        val on = alertsOn()
        if (open && !on) activity.startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))
        invoke.resolve(JSObject().put("on", on))
    }

    // ------------------------------------------------------------ phone control
    /** Ultron's hands (PhoneControl.kt). The page asks your yes before risky taps. */
    @Command
    fun control(invoke: Invoke) {
        val a = invoke.parseArgs(ControlArgs::class.java)
        if (a.op == "open") {
            val opened = PhoneControl.openApp(activity, a.text)
            if (opened == null) invoke.reject("I couldn't find an app called ${a.text}.")
            else invoke.resolve(JSObject().put("said", "Opened $opened."))
            return
        }
        if (a.op == "perms") {
            invoke.resolve(perms())
            return
        }
        if (a.op == "grant") { // microphone, phone, sms, contacts or notifications
            if (a.text !in listOf("microphone", "phone", "sms", "contacts", "notifications")) invoke.reject("Unknown permission ${a.text}.")
            else if (granted(a.text)) invoke.resolve(perms())
            else requestPermissionForAlias(a.text, invoke, "afterGrant")
            return
        }
        if (a.op == "settings") {
            activity.startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
            invoke.resolve(JSObject().put("on", PhoneControl.instance != null))
            return
        }
        val hands = PhoneControl.instance
        if (a.op == "status" || hands == null) {
            if (hands == null && a.op != "status") {
                invoke.reject("Phone control is off. Turn on Ultron phone control in Settings, Accessibility.")
            } else invoke.resolve(JSObject().put("on", hands != null))
            return
        }
        when (a.op) {
            "screen" -> invoke.resolve(hands.screen())
            "tap" -> if (hands.tap(a.n)) invoke.resolve() else invoke.reject("There's no item ${a.n} to tap.")
            "type" -> hands.type(a.n, a.text)?.let { invoke.reject(it) } ?: invoke.resolve()
            "scroll" -> if (hands.scroll(a.text != "up")) invoke.resolve() else invoke.reject("Nothing to scroll here.")
            "press" -> if (hands.press(a.text)) invoke.resolve() else invoke.reject("I can't press ${a.text}.")
            else -> invoke.reject("Unknown phone control ${a.op}.")
        }
    }

    // ------------------------------------------------------------ always listen
    /** WakeService.kt: hears the wake word while the app is closed. */
    @Command
    fun wake(invoke: Invoke) {
        val a = invoke.parseArgs(WakeArgs::class.java)
        val prefs = activity.getSharedPreferences(WakeService.PREFS, Context.MODE_PRIVATE)
        val service = Intent(activity, WakeService::class.java)
        when (a.op) {
            "start" -> {
                if (!granted("microphone")) { // notifications are asked too, but only the mic is required
                    val wanted = if (Build.VERSION.SDK_INT >= 33) arrayOf("microphone", "notifications") else arrayOf("microphone")
                    requestPermissionForAliases(wanted, invoke, "afterWake")
                    return
                }
                if (Build.VERSION.SDK_INT >= 33 && !granted("notifications") && !prefs.getBoolean("askedNotes", false)) {
                    prefs.edit().putBoolean("askedNotes", true).apply() // ask once; the service runs without it
                    requestPermissionForAlias("notifications", invoke, "afterWake")
                    return
                }
                prefs.edit().apply {
                    if (a.name.isNotBlank()) putString("name", a.name)
                    if (a.lang.isNotBlank()) putString("lang", a.lang)
                }.apply()
                if (Build.VERSION.SDK_INT >= 26) activity.startForegroundService(service) else activity.startService(service)
                invoke.resolve(JSObject().put("on", true))
            }
            "stop" -> {
                activity.stopService(service)
                invoke.resolve(JSObject().put("on", false))
            }
            "take" -> {
                val heard = prefs.getString("pending", "") ?: ""
                prefs.edit().remove("pending").apply()
                (activity.getSystemService(Context.NOTIFICATION_SERVICE) as android.app.NotificationManager).cancel(42)
                invoke.resolve(JSObject().put("heard", heard).put("on", WakeService.running))
            }
            else -> invoke.resolve(JSObject().put("on", WakeService.running))
        }
    }

    @PermissionCallback
    private fun afterWake(invoke: Invoke) {
        if (granted("microphone")) wake(invoke) else invoke.reject("Microphone permission is needed to hear your wake word.")
    }
}
