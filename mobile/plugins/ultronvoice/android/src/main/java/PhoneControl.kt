package com.ultron.voice

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.content.Context
import android.content.Intent
import android.graphics.Path
import android.graphics.Rect
import android.os.Bundle
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import app.tauri.plugin.JSArray
import app.tauri.plugin.JSObject

/**
 * Ultron's hands on the phone: Android's accessibility service, the same tree screen
 * readers use. It reads what is on screen (numbered), taps, types, scrolls, and presses
 * Back / Home / Recents. It only acts when the Ultron app asks; the app asks your yes
 * before anything that sounds like send, pay, buy or delete. Password fields are never
 * typed into (checked here, by Android's own flag).
 */
class PhoneControl : AccessibilityService() {
    companion object {
        @Volatile var instance: PhoneControl? = null
        private const val MAX_ITEMS = 80

        fun openApp(context: Context, name: String): String? {
            val pm = context.packageManager
            val launcher = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
            val want = name.trim().lowercase()
            val apps = pm.queryIntentActivities(launcher, 0)
            val hit = apps.firstOrNull { it.loadLabel(pm).toString().lowercase() == want }
                ?: apps.firstOrNull { it.loadLabel(pm).toString().lowercase().contains(want) }
                ?: return null
            val intent = pm.getLaunchIntentForPackage(hit.activityInfo.packageName) ?: return null
            context.startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            return hit.loadLabel(pm).toString()
        }
    }

    private var items: List<AccessibilityNodeInfo> = emptyList()

    override fun onServiceConnected() { instance = this }
    override fun onDestroy() { instance = null; super.onDestroy() }
    override fun onAccessibilityEvent(event: AccessibilityEvent?) {}
    override fun onInterrupt() {}

    private fun label(n: AccessibilityNodeInfo): String =
        listOfNotNull(n.text?.toString(), n.contentDescription?.toString(), n.hintText?.toString())
            .firstOrNull { it.isNotBlank() }?.replace(Regex("\\s+"), " ")?.take(80) ?: ""

    /** The visible buttons, fields and texts, numbered from 1, top to bottom. */
    fun screen(): JSObject {
        val found = ArrayList<AccessibilityNodeInfo>()
        fun walk(n: AccessibilityNodeInfo?) {
            if (n == null || found.size >= MAX_ITEMS || !n.isVisibleToUser) return
            if (n.isClickable || n.isEditable || n.isScrollable || label(n).isNotEmpty()) found.add(n)
            for (i in 0 until n.childCount) walk(n.getChild(i))
        }
        val root = rootInActiveWindow
        walk(root)
        items = found
        val list = JSArray()
        found.forEachIndexed { i, n ->
            val kind = when {
                n.isEditable -> "field"
                n.isClickable -> "button"
                n.isScrollable -> "list"
                else -> "text"
            }
            list.put(JSObject().put("n", i + 1).put("kind", kind).put("label", label(n)).put("password", n.isPassword))
        }
        return JSObject().put("app", root?.packageName?.toString() ?: "").put("items", list)
    }

    private fun item(n: Int): AccessibilityNodeInfo? = items.getOrNull(n - 1)

    fun tap(n: Int): Boolean {
        val node = item(n) ?: return false
        var up: AccessibilityNodeInfo? = node
        while (up != null && !up.isClickable) up = up.parent
        if (up != null && up.performAction(AccessibilityNodeInfo.ACTION_CLICK)) return true
        val r = Rect().also { node.getBoundsInScreen(it) } // nothing clickable: tap its middle
        val path = Path().apply { moveTo(r.exactCenterX(), r.exactCenterY()) }
        return dispatchGesture(GestureDescription.Builder().addStroke(GestureDescription.StrokeDescription(path, 0, 60)).build(), null, null)
    }

    fun type(n: Int, text: String): String? {
        val node = item(n) ?: return "There's no item $n on the screen."
        if (node.isPassword) return "I don't type passwords. Please type it yourself."
        if (!node.isEditable) return "Item $n isn't a text field."
        val args = Bundle().apply {
            putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, text)
        }
        node.performAction(AccessibilityNodeInfo.ACTION_FOCUS)
        return if (node.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)) null else "That field didn't take the text."
    }

    fun scroll(down: Boolean): Boolean {
        val list = items.firstOrNull { it.isScrollable } ?: return false
        return list.performAction(
            if (down) AccessibilityNodeInfo.ACTION_SCROLL_FORWARD else AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD
        )
    }

    fun press(key: String): Boolean {
        val action = when (key) {
            "back" -> GLOBAL_ACTION_BACK
            "home" -> GLOBAL_ACTION_HOME
            "recents" -> GLOBAL_ACTION_RECENTS
            "notifications" -> GLOBAL_ACTION_NOTIFICATIONS
            else -> return false
        }
        return performGlobalAction(action)
    }
}
