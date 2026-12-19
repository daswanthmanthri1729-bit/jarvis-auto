# Ultron app screens: prompts for Google Stitch

Paste **the style block plus one screen** into Stitch for each screen (choose "Web", desktop size).
When you're happy with a screen, export it (**Code → HTML/CSS** and a **PNG screenshot**) and send both back,
and the real app gets built to match.

---

## Style block (put this at the top of every prompt)

> Dark futuristic AI assistant app called ULTRON, in the style of a J.A.R.V.I.S. heads-up display.
> Background near-black navy (#061118) with a faint moving grid floor. Accent colour glowing orange (#FF5A1F),
> secondary soft amber (#FFB27A), text off-white (#E8E2DC), muted text grey (#8A8F96), thin 1px lines in
> dark teal-grey (#1C2B33). Rounded corners 10px. Font: "Segoe UI" for text, a monospace (Cascadia Mono) for
> small uppercase labels with wide letter spacing. Subtle orange glow on active elements, no gradients on text,
> no stock photos, no emoji. Every button and switch at least 44px tall. High contrast, readable.

---

## 1. Home (the big HUD window)

> Full-screen desktop window. Centre: a large glowing orange energy-core orb (circular, with turning thin HUD
> rings around it and short vertical voice-level bars on its left and right). Under the orb: one status word in
> uppercase monospace ("LISTENING", "THINKING", "SPEAKING", "STANDBY").
> Top bar, left: "ULTRON" wordmark in orange monospace with wide letter spacing. Top bar, right: the time and date,
> then a row of round icon buttons: Vision (eye), Chats (speech bubbles), API keys (key), Permissions (shield),
> Activity (clock with arrow), Settings (gear), Close (X).
> Bottom: a chat strip showing the last 3 messages (your message right-aligned in grey, Ultron's reply left-aligned
> in amber), and under it a text box "Type to Ultron…" with a mic button and a send button.
> Bottom corners: small decorative circuit lines and three tiny circular gauges (30%, 50%, 70%).

## 2. Siri-style popup card (when you say "Ultron")

> A small floating card, 400×110px, for the top-right corner of a Windows desktop, over a blurred wallpaper.
> Dark (#140505) with a thin orange border and soft orange outer glow. Left: a 90px glowing orange orb.
> Right: one or two lines of text. Show three versions side by side: (a) "Listening…" in amber with the orb bright,
> (b) the user's words in quotes in light grey: “What's the weather tomorrow?”, (c) Ultron's answer in amber:
> "Tomorrow will be sunny, 31 degrees." with the orb pulsing.

## 3. API keys screen (side panel)

> A right-side panel, 380px wide, sliding over the HUD with the HUD dimmed behind it. Header: "API KEYS" in orange
> uppercase monospace and an X close button.
> Note at the top in grey: "Saved only on this PC. Never paste a key into a chat."
> Section "BRAIN (ONLINE)": a dropdown "Which brain answers you" showing "OpenRouter"; under it a row:
> label "OpenRouter" with a small orange tag "saved …9f2a", a password field "Paste a new one to replace it",
> a "Save" button and a "Remove" button.
> Section "OTHER SERVICES (OPTIONAL)": the same row style for Tavily (web search), Telegram bot token, Composio,
> n8n MCP URL, n8n token, Gmail address, Gmail app password; some show "saved …ab12", others "not set".
> A green-free, orange-only status line after saving: "Key saved. It works from your next question."

## 4. Permissions screen (side panel)

> A right-side panel, 520px wide, over the dimmed HUD. Header "PERMISSIONS" in orange monospace and an X button.
> Grey intro: "What Ultron may do by itself."
> Two buttons in a row: "Allow everything, don't ask" (orange outline, highlighted) and "Allow everything, ask first".
> Then a list of 11 rows, each a rounded box with: a large switch and its label on the left, and a smaller
> "Ask first" checkbox on the right. Rows: Open and close apps and websites · Type, click and press keys on the PC ·
> Browse and search the web · Find, open and move files · Lock, sleep, restart and shut down · Read and write email ·
> Reminders and calendar · Volume, music and brightness · Edit videos · Team agents that work on their own ·
> Stock signals, backtests and paper trades. Most switches on (orange), one off (grey).
> Footer note in grey: "Real-money trades and sending email always ask for your yes."

## 5. Chats screen (side panel)

> A right-side panel, 520px wide, over the dimmed HUD. Header "CHATS" in orange monospace and an X button.
> A search box "Words in a chat". Then chats grouped by day with orange day headings ("Saturday, 19 December",
> "Friday, 18 December"). Each message is a rounded box: a bold name ("You" or "Ultron" in orange) and the time
> with a small tag "voice" or "phone" on the right, then the text. Your messages have a dashed border, Ultron's a
> solid one. At the bottom a quiet button "Delete all chats…".

## 6. Settings screen (side panel)

> A right-side panel, 380px wide, over the dimmed HUD. Header "SETTINGS" and an X button. Groups with small
> uppercase legends: THEME (five round colour swatches, orange selected), LOOK (dropdown: Orb / Humanoid),
> CORE (dropdown: Energy core / Neural orb / Classic web), BRAIN (dropdown: Cloud first / Local only),
> VOICE (dropdowns for ears, language and voice, a slider "Pause before answering"), PRIVACY (checkbox
> "Lock this Ultron to me" with a grey explanation), PHONE (button "Pair my phone").
> At the bottom three full-width outline buttons: "Replay the setup tour", "Reset to defaults", "Support Ultron ♥".
