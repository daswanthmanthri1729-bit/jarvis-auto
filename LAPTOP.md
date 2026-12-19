# Running jarvis-auto on a Windows 11 laptop

This repo is [OpenUltron](https://github.com/codeWithNitish01/OpenUltron) (Apache-2.0, see `LICENSE` and `NOTICE`).
The only thing removed is the 77 MB macOS Ollama binary, which a Windows laptop never uses.

## 1. Install (once)

1. Install [Git](https://git-scm.com/download/win), then clone this repo and open the folder.
2. Double-click **`Setup Ultron.cmd`**. It installs uv and Node.js (via winget) if they are missing, then the Python and frontend dependencies.
3. Get a free key at [build.nvidia.com](https://build.nvidia.com) and follow README steps 3 and 4 (the free model router).
4. Open Ultron and click the **key icon** at the top (API keys): choose the brain, paste its key, Save. Or double-click **`Add API key.cmd`**, pick the online brain (1 = OpenRouter, 2 = NVIDIA, 3 = Gemini), and paste your key. You won't see it as you paste; that's on purpose. It is saved in `C:\Users\<you>\.openjarvis\cloud-keys.env`, outside the repo, so it is never committed. Then quit Ultron from the tray and start it again. Other keys (Telegram, Zerodha and so on) go in that same file; see README "Keys".
5. Double-click **`Start Ultron.cmd`** and say *"Ultron, what's the weather?"*

Laptop tips: plug in the charger the first time (the first run downloads speech models).
Use a headset if the laptop mic picks up its own speaker.

## 2. Use it like OpenClaw

OpenClaw is a personal agent you message from your phone, which then does the work on your computer. Ultron already has the same pieces:

- **Chat from your phone.** Create a bot with @BotFather in Telegram and put its token in `cloud-keys.env`:
  `TELEGRAM_BOT_TOKEN=...`
  Text it or send a voice note, and you get a reply back. The laptop must be on with Ultron running.
- **Do things on the PC.** Say or text *"pilot mode, ..."* and it drives the mouse and keyboard. It asks you before posting, sending or paying.
- **OpenClaw skills.** Ultron can install skills from the OpenClaw skill index:

  ```bat
  uv run ultron skill search <word>
  uv run ultron skill install openclaw:<skill-name>
  uv run ultron skill list
  ```

  Read a skill before you install it. Leave `--with-scripts` off unless you trust it, because that flag runs the skill's own code on your laptop.

## 3. Stock trading (NSE, Zerodha)

The `trading/` folder is [StoMar](https://github.com/uttampaliwal/stomar) (Apache-2.0, commit `f48b7b6`).
Of the trading repos you suggested, it's the only one with a licence that also has real broker code.
`Setup Ultron.cmd` installs it.

> **Not financial advice. You can lose real money.** StoMar's own report (`trading/docs/REAL_MONEY_READINESS.md`)
> says it is **not ready for real money yet**. Retrain the models, check the broker connection, and paper-trade
> for weeks first. You are responsible for every order.

### Ask Ultron

| You say | What happens |
|---|---|
| *"Ultron, what's the signal for Reliance?"* | StoMar's AI says BUY or SELL, with a confidence score. |
| *"Ultron, show my portfolio."* | Shows your **paper** portfolio. Add *"live"* to see your real Zerodha account. |
| *"Ultron, buy 2 TCS."* | Places a **paper** trade after you say yes. |
| *"Ultron, buy 2 TCS live."* | Places a **real** Zerodha market order. Ultron says "REAL MONEY" and waits for your yes. |

The safety rules:

- Ultron only trades when your own words ask for a trade, and every trade waits for your "yes".
- A real order needs you to say "live" or "real". Without that word it is always paper.
- Limits: 10 orders a day, and 1,000 shares per voice order. StoMar's risk checks (position size, daily loss, old prices) also run on every order.
- With the owner lock on (Settings), only your own Ultron window can trade. Telegram and other copies of Ultron can't.

### First time: train the models (once, it takes a while)

```bat
cd trading
uv run src/automation/run_pipeline.py --train-all
uv run src/automation/run_daily.py --backfill
```

### Turn on live trading (only when you're ready)

1. Get a Zerodha **Kite Connect** developer app (it's a paid Zerodha plan). It gives you the API key.
2. Create `trading\.env` with all five lines below. It's git-ignored, so it never gets committed. Live trading stays off unless every line is set:

   ```ini
   STOMAR_KITE_API_KEY=your_api_key
   STOMAR_KITE_ACCESS_TOKEN=todays_access_token
   STOMAR_LIVE_TRADING=true
   STOMAR_LIVE_ACCOUNT_APPROVED=true
   STOMAR_LIVE_CONFIRMATION=I_CONFIRM_REAL_MONEY_TRADING
   ```

3. The Kite access token expires every day, so log in to Kite each morning and put the new token in `.env`.
4. Test the connection first. This only reads your account and never places an order:

   ```bat
   cd trading
   uv run python scripts/validate_kite_sandbox.py
   ```

To turn live trading off again, delete the `STOMAR_LIVE_TRADING=true` line from `.env`.

StoMar's own dashboard (`trading\start_dev.bat`) uses the same ports as Ultron (8000 and 5173), so close Ultron before you open it.

## 4. Trading and finance skills (307 skills)

`Setup Ultron.cmd` adds these skill collections (all MIT) to `%USERPROFILE%\.openjarvis\config.toml` (see `configs/trading-skills.toml`) and imports them:

| Collection | Skills | What for |
|---|---|---|
| [TraderMonty claude-trading-skills](https://github.com/TraderMonty/claude-trading-skills) | 86 | Technical analysis, screening, market breadth, regime, position sizing, journaling |
| [Day Trader Skill](https://github.com/Jakeschincariol/day-trader-skill) | 11 | Scanner, entry/exit timing, news, budget, risk (US market) |
| [reddygopalkrishna trading-skills](https://github.com/reddygopalkrishna/trading-skills) | 21 | Indicators, patterns, F&O, scanning, backtesting |
| [26 quant trading skills](https://github.com/Kryhr/26-quant-trading-skills) | 31 | Quant strategy design, portfolio construction, overfitting checks |
| [Octagon AI skills](https://github.com/OctagonAI/skills) | 67 | Company and market research (needs a free Octagon API key, see its README) |
| [finance_skills](https://github.com/JoelLewis/finance_skills) | 91 | Financial-services analysis |

Use them by typing to Ultron's agent, which picks the right skill itself:

```bat
uv run ultron ask "Use the market regime skill: is the market risk-on today?"
uv run ultron chat
uv run ultron skill list
```

Good to know:

- These skills work with Ultron's typed agent (`ultron ask` / `ultron chat`), not yet with the voice orb.
- Their helper scripts are **not** imported, for safety. Skills that need them work as instructions only. To import a collection's scripts, read them first, then run `uv run ultron skill sync --with-scripts`.
- Some skills expect paid data APIs (for example FMP or Octagon keys). Their own README says which.
- Many are written for the US market. For NSE orders, use StoMar (section 3).
- To update them later: `uv run ultron skill sync`.

## 5. Video editing by voice

Ultron can edit videos on your laptop, offline and free. It uses [FFmpeg](https://ffmpeg.org) (installed by `Setup Ultron.cmd`),
[faster-whisper](https://github.com/SYSTRAN/faster-whisper) (Ultron's own speech recognition) and [PySceneDetect](https://github.com/Breakthrough/PySceneDetect).
The silence cut borrows [video-use](https://github.com/browser-use/video-use)'s trick: a 30 ms fade at every cut, so you never hear a pop.

First find the video, then say what to do with it by its number:

| You say | What you get (next to the original, which is never changed) |
|---|---|
| *"Ultron, find my latest video in Downloads."* | A numbered list of videos. |
| *"Add subtitles to number 1."* | `clip_subtitles.srt` |
| *"Burn subtitles into number 1."* | `clip_subtitled.mp4` with the words on screen, plus the `.srt` |
| *"Cut the silences out of number 1."* | `clip_tight.mp4` without the pauses |
| *"Split number 1 into scenes."* | A `clip_scenes` folder with one file per scene |
| *"Trim number 1 from 0:10 to 0:45."* | `clip_trimmed.mp4` |
| *"Join numbers 1, 2 and 3."* | `clip_merged.mp4` |

Each job runs in the background. Ultron tells you out loud (and on Telegram) when it's done. It does one video at a time.

Good to know:

- The first subtitle job downloads the speech model (about 500 MB) once.
- Joining needs clips with the same size and frame rate. Clips from the same phone are fine.
- [OpenCut](https://github.com/OpenCut-app/OpenCut) (a full timeline editor) and [HyperFrames](https://github.com/heygen-com/hyperframes) (animated graphics) are separate apps. They aren't built into Ultron. Install them from their own pages if you want them.

## 6. Backtesting and quant frameworks

The `quant/` folder is its own small project. The frameworks are installed as packages, never copied into this repo.

**Backtest by voice (VectorBT, installed by setup):**
*"Ultron, backtest the RSI strategy on TCS over 5 years."* It runs `sma` (20/50 crossover), `rsi` (30/70) or `macd`,
with 0.1% fees, and compares the result with simply buying and holding. This is research only and never places a trade.
Past results don't predict the future.

**The other frameworks (optional, install when you want them):**

| Framework | Install | Licence | What for |
|---|---|---|---|
| [Backtrader](https://github.com/mementum/backtrader) | `cd quant` then `uv sync --extra backtrader` | GPL-3.0 | Write your own strategies in Python |
| [Microsoft Qlib](https://github.com/microsoft/qlib) | `uv sync --extra qlib` | MIT | AI quant research. Needs its own data download, see its README |
| [FinRL](https://github.com/AI4Finance-Foundation/FinRL) | `uv sync --extra finrl` | MIT | Reinforcement-learning trading research (heavy) |
| [Freqtrade](https://github.com/freqtrade/freqtrade) | `uv sync --extra freqtrade` | GPL-3.0 | Crypto trading bots. Needs exchange API keys |
| [LEAN](https://github.com/QuantConnect/Lean) | `uv sync --extra lean` | Apache-2.0 | QuantConnect's engine. Needs Docker and a QuantConnect account |

Licence notes: [VectorBT](https://github.com/polakowo/vectorbt) has a "Commons Clause", so it's free for personal use, but you can't sell a product built on it.
GPL tools are fine for personal use. Only pick them if you plan to share your changes under GPL.

## 7. Wake word "Optimus" and the HUD look

- **Give it your own name:** Ultron window → Settings → **Name** (for example *Friday*), then Save. It then answers to that name everywhere (the tray app, the Ultron window and the phone) and calls itself by it. "Ultron" and "Optimus" keep working too.
- Say **"Optimus"** (or "Hey Optimus, ...") as well as "Ultron". The HUD window jumps to the front, so you see it listen and then answer out loud.
- Ultron's core is your energy-core picture (`frontend/public/ultron-core.jpg`). It turns slowly, spins faster while thinking, brightens while listening, and swells and glows with the voice while it speaks. Around it are pieces from the J.A.R.V.I.S picture, in orange: turning HUD rings, voice bars at its sides that move while it speaks or hears you, a moving floor grid, and circuit lines with gauges in the bottom corners. To go back to the neural orb: Settings → Core. To pick another colour: Settings → Theme.

**How Ultron shows up when you call it.** Right-click the Ultron tray icon → **Look when called**:

- **Both** (the default): a small Siri-style card pops up at the top right *and* the full HUD window comes to the front.
- **Siri-style popup only**: just the card. It shows the orb and one line of text ("Listening…", then your words, then Ultron's answer), glows while listening, moves with the voice while speaking, stays a few seconds after the answer (for a follow-up), then fades. Click it to open the full HUD. The HUD also doesn't open by itself when Ultron starts.
- **Full HUD window only**: just the big window, no card.

## 7b. Control Ultron from the app: keys, permissions, chats

Three icons at the top of the Ultron window:

- **Key icon: API keys.** Choose which brain answers you (OpenRouter, NVIDIA, Gemini, OpenAI, Claude, DeepSeek, GLM) and paste its key. It works from your next question, no restart. Also Tavily (web search), Telegram, Composio, n8n and Gmail; those need Ultron restarted from the tray. Keys are saved only on this PC (`.openjarvis\cloud-keys.env`), and the app only ever shows their last 4 characters. Zerodha's real-money keys stay in the trading folder's `.env` on purpose (section 3).
- **Shield icon: Permissions.** One switch per ability: apps and websites, typing and clicking, web, files, lock and power, email, calls and messages, reminders, media, video, team agents, trading. Off: Ultron says it isn't allowed. **Ask first** off: it does risky steps (closing apps, shutting down, moving files, clicking buttons that may send or delete) without waiting for your yes. **Allow everything, don't ask** turns all of it on at once. Real-money trades, calls, texts, WhatsApp and sending email always ask, whatever you set.
- **Chat icon: Chats.** Every chat, typed in the app or spoken to the tray app, newest first, grouped by day, with search. **Delete all chats** clears them.

Keys, permissions and deleting chats work only on this PC, not from the phone. With the owner lock on, only your own window can change them.

## 8. Blender

Install [Blender](https://www.blender.org/download/) 5.1 or newer first.

**Blender MCP: Ultron's agent controls Blender directly.**
The `blender/` folder is [vinhelysia/blender-mcp](https://github.com/vinhelysia/blender-mcp) (MIT, commit `a23c7fc`), with 26 tools.
`Setup Ultron.cmd` registers it in `%USERPROFILE%\.openjarvis\mcp-servers.json`. One-time step in Blender:
Edit → Preferences → Extensions → Get Extensions → search **"MCP"** → install the official Blender Lab MCP extension → enable it → click **Start MCP Server**.
Then type, for example:

```bat
uv run ultron ask "In Blender, add a cube and a camera looking at it, then render a preview"
```

**Blender skills (162, MIT or Apache-2.0), imported by setup:**
[Blender AI Plugin](https://github.com/proyecto26/blender-ai-plugin) (98), [CC Blender Skill](https://github.com/RobLe3/cc-blender-skill) (30),
[EL4CTEO Blender Skills](https://github.com/EL4CTEO/blender-skills) (28), [Blender Agent Skills](https://github.com/oh-ashen-one/blender-agent-skills) (4 of 5: staged building, isolated sessions, visual checks),
[Blender MCP Skill](https://github.com/zq940222/blender-mcp-skill) (1, Apache-2.0), and Blender MCP's own usage guide (1). Ultron's agent picks the right one itself.
Some of these skills name tools from another Blender MCP (`execute_blender_code`, `get_scene_info`); Ultron's Blender MCP has the same abilities as `blender_execute_python` and `blender_get_objects_summary`.
One Blender Agent Skills skill (staged scene construction) is skipped: its file has no `name` field.

**Blender Copilot (optional, a Blender add-on):** [Blender-Copilot](https://github.com/halilogia/Blender-Copilot) is GPL-3.0 and runs inside Blender.
Download it from its page and install it in Blender (Edit → Preferences → Add-ons → Install from Disk).

**Not included:** [Blender Agent](https://github.com/hotspoons/blender-agent) has no licence, so its code can't be reused. [Blender MCP Pro](https://github.com/youichi-uda/blender-mcp-pro) is a paid product with a license key and no open licence.

Good to know:

- Blender control works through typing (`ultron ask` / `ultron chat`), not the voice orb. By voice, Pilot mode can still click around Blender's window.
- If you already had a `mcp-servers.json`, setup leaves it alone. Add the `blender` entry from `Setup Ultron.cmd` to it yourself.

## 9. General agent skills (391)

`Setup Ultron.cmd` also imports these, so Ultron's agent plans, checks its work and follows proven workflows when you type to it (`uv run ultron ask` / `uv run ultron chat`):

| Collection | Licence | Skills |
|---|---|---|
| [Superpowers](https://github.com/obra/superpowers) | MIT | 15: brainstorming, planning, TDD, debugging, code review, subagents |
| [Matt Pocock Skills](https://github.com/mattpocock/skills) | MIT | 30: problem-solving, specs, design (unfinished drafts left out) |
| [Everything Claude Code](https://github.com/affaan-m/everything-claude-code) | MIT | 329 from its main `skills/` folder (its translated copies are left out) |
| [Anthropic Skills](https://github.com/anthropics/skills) | Apache-2.0 | 17: Word, Excel, PowerPoint, PDF, frontend design, web testing and more |

Left out: Anthropic's `doc-coauthoring` (no licence file) and `claude-api` (fails Ultron's skill check; its description is too long).
[Agent Skills Collection](https://github.com/sollexia/agent-skills) is a list of links with no skills in it, so there is nothing to import.

Some skills only make sense for coding work. Ultron's agent picks one only when the task fits.

## 10. OpenHands coding agent

[OpenHands](https://github.com/OpenHands/software-agent-sdk) (MIT) is a coding agent: it reads your code, edits files and runs commands (PowerShell on Windows) until the task is done.
`Setup Ultron.cmd` installs it (SDK 1.66, the newest that works alongside Ultron's Telegram bot). It needs Python 3.12 or newer; setup says so if it was skipped.

Open a terminal **in the project folder you want it to work on**, then:

```bat
uv run --project "C:\path\to\jarvis-auto" ultron ask --agent openhands "Add a test for the login function and make it pass"
```

- It uses the same model as Ultron (your free model router, or the provider in `ULTRON_PROVIDER`), so it needs no new key.
  To give it a different model: set `LLM_MODEL` (for example `openai/gpt-5.5`), `LLM_API_KEY` and, if needed, `LLM_BASE_URL`.
- It stops after 60 steps per request.
- **It runs commands without asking first**, inside the folder you start it in. Use it on a project under Git, so you can undo its changes. Small free models may struggle with big tasks.

## 11. Ultron's core team

Give a goal to the **Chief of Staff**. It plans the work, hands tasks to the team (several at once when they don't depend on each other), checks the answers and reports back.

```bat
uv run ultron team "Research the 5 best free AI video editors, then write a short YouTube script comparing them"
uv run ultron team --member trading_analyst "Backtest RSI and MACD on TCS over 5 years"
uv run ultron team --list
```

| Member | Does | Safety |
|---|---|---|
| Research Analyst | Deep and web research, competitor facts, fact-checking with sources | Reads only |
| Software Engineer | Writes, fixes and tests code in the current folder (OpenHands, section 10) | **Asks you before it starts** |
| Security Reviewer | Reviews code and recent changes for weaknesses | Reads only |
| Video Editor | Trims, joins, subtitles with FFmpeg | **Asks before every command** |
| Blender Engineer | Builds 3D scenes in your running Blender (section 8) | **Asks you before it starts** |
| Trading Analyst | Signals and backtests for NSE stocks | Analysis only: it has no way to place orders |
| Content Writer | Scripts, posts, articles, emails | Can save text files |
| Business Analyst | Markets, competitors, opportunities, leads | Reads and writes reports |
| Ultron AI Research Lab | Finds and rates new AI models, GitHub repos, skills, frameworks (licence, health, fit, cost, security) | Reads and reports only: it has no tools to install anything |

- The approvals are enforced in code, not just asked for in the instructions. With no terminal to answer on (for example a scheduled run), the answer is **no**.
- Team members can't start other agents; only the Chief of Staff delegates.
- Spending money, trading, publishing and installing stay your decision: the team recommends, you approve.
- Add your own member: copy a file from `src/ultron/agents/templates/` (for example `researcher.toml`) to `%USERPROFILE%\.openjarvis\templates\`, give it a new `id`, and keep `team = true`.

**By voice:** say *"Ultron, ask the team to research the best budget laptops and write me a short comparison"* (or name one member: *"ask the trading analyst to backtest RSI on TCS"*).
The team works in the background. When it's done, Ultron says a short summary, sends the report to Telegram, and saves the full report in `%USERPROFILE%\.openjarvis\team-reports\`. One team job runs at a time.

**Approvals by voice:**
- Name the Software Engineer or the Blender Engineer (*"ask the software engineer to make a to-do app"*) and Ultron asks first. Say **yes** and that member starts; say **cancel** and nothing happens. Your yes covers that one start only.
- By voice, the Software Engineer works in its own folder, `%USERPROFILE%\UltronWorkspace`, never in Ultron's own code.
- Every other question the team would ask mid-run is answered **no**: shell commands (the Video Editor's), and risky members the Chief of Staff tries to bring in. The report says so. For those, type `uv run ultron team "..."` in a terminal and answer each question there.

## 12. Your apps through Composio, and your n8n workflows

`Setup Ultron.cmd` adds both to `%USERPROFILE%\.openjarvis\mcp-servers.json`. Each stays off until you put its key in `%USERPROFILE%\.openjarvis\cloud-keys.env` (on the laptop, never in a chat).

**Composio** (MIT): Gmail, Slack, Notion, GitHub, Google Sheets and hundreds more apps.
1. Sign in at [dashboard.composio.dev](https://dashboard.composio.dev), open **AI Clients setup** (Composio Connect), and copy your **consumer API key**.
2. Add this line to `cloud-keys.env`: `COMPOSIO_CONSUMER_KEY=your-key`
3. Try: `uv run ultron ask "Find my 3 most recent unread emails"`. The first time you use an app, Composio gives you a sign-in link for that app.

**n8n** (Sustainable Use License: free for your own use): run your own n8n workflows.
1. In n8n, add an **MCP Server Trigger** node to a workflow, connect the tools you want Ultron to use, set **Authentication** to **Bearer Auth** with a long random token, and activate the workflow.
2. Copy the trigger's **Production URL**, then add to `cloud-keys.env`:
   `N8N_MCP_URL=https://your-n8n/mcp/your-path` and `N8N_MCP_TOKEN=your-token`

**Safety:**
- Anything that acts in your apps or runs a workflow **asks you first** on the terminal. Composio's search, schema and sign-in-link tools only look things up, so they don't ask.
- With no terminal to answer on, the answer is no. `ultron ask` used to answer yes to every such question by itself; it now really asks you (this also covers `shell_exec`).
- These work when you type (`ultron ask`, `ultron chat`), and for team members whose template lists them. They don't work by voice yet.

## 13. Calls, texts and WhatsApp

Ultron calls and messages from your laptop through apps you already have. Each one is read back to you first ("I'll WhatsApp Mom: I'll be late. Say yes to send") and only happens after your yes, whatever Permissions say.

**Set up once:**

1. **WhatsApp:** install **WhatsApp** from the Microsoft Store and link it to your phone (scan the QR code).
2. **Calls and SMS:** open **Phone Link** (built into Windows 11), choose Android, and pair your phone (scan the QR code, allow calls and messages on the phone). For calls, also turn on Bluetooth on both and follow Phone Link's "Calls" setup.
3. **Contacts:** tell Ultron numbers by voice: *"Ultron, save Mom's number as 98765 43210"*. Ten-digit numbers get +91; set `ULTRON_COUNTRY_CODE` in `cloud-keys.env` for another country. They're kept in `%USERPROFILE%\.openjarvis\contacts.json`.

**Say:**

- *"Call Mom"* or *"Call 98765 43210"*: Phone Link dials it on your phone; you talk through the laptop.
- *"Text Ravi I'm on my way"*: an SMS through Phone Link.
- *"WhatsApp Mom I'll be late"*: WhatsApp Desktop opens her chat with the message typed and Ultron presses Send.
- *"Who are my contacts?"*

Ultron only presses Send when WhatsApp or Phone Link is the window in front. If something else is, it leaves the message typed in and tells you to press Send.

**New messages:** once the Ultron Android app is installed with notification access, it tells the laptop when a WhatsApp, SMS or missed call comes in, and Ultron says *"Sir, a WhatsApp message from Mom."* It says who it's from, never the message itself. Windows doesn't let Ultron read other apps' notifications, so this needs the phone app.

## 13b. Ultron controls the whole PC and phone

- **PC:** Ultron opens and closes apps, browses in its own Edge window, and clicks, types and presses keys in any Windows app ("open Settings and turn on night light").
- **Phone:** the Android app can do the same on the phone after you turn on *Phone control* (Settings > Phone in the app, then Accessibility). Say *"open WhatsApp and show my chats"* or *"turn on dark mode"*. See `mobile/README.md`.
- **Safety, on both:** anything that sends, pays, buys or deletes waits for your spoken yes. Passwords are never typed.

## 14. Startup mode: the team as a founding team

Four more team members work like a small startup team. Each one uses ready-made skills from licensed repos:

| Member | What it does | Skills from |
|---|---|---|
| Product Manager | problem, users, MVP spec, roadmap | write-spec, product-discovery, sprint-planning and more |
| Designer | screens, user flow, landing page draft | ux-copy, landing-page-generator, design-critique and more |
| Growth and Sales Lead | first customers, channels, 30-day launch plan, outreach drafts | marketing-plan, launch, cold-email and more |
| CFO | costs, pricing check, break-even, 12-month forecast | cfo-advisor, saas-metrics-coach, forecast and more |

The skills come from [anthropics/knowledge-work-plugins](https://github.com/anthropics/knowledge-work-plugins) (Apache-2.0), [alirezarezvani/claude-skills](https://github.com/alirezarezvani/claude-skills) (MIT) and [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) (MIT). `Setup Ultron.cmd` adds them from `configs\startup-skills.toml`. If a skill is not installed, the member works without it.

**Start a startup.** Say *"Ultron, start a startup: an app that plans meals from what's in my fridge"*, or in a terminal:

```
uv run ultron startup "An app that plans meals from what is in my fridge"
```

The team works through a task board in this order, and each member reads the work before it:
1. Market research
2. Product spec
3. Design
4. Launch plan
5. Money
6. Pitch

Ultron tells you as each step is done. The reports are saved in `%USERPROFILE%\.openjarvis\startup\<date>_<idea>\`.

**What the team does not do.** The team only researches and writes. It never sends messages, publishes, signs up or spends money. Those are your steps on the same board:
- build the MVP;
- publish the landing page;
- send the outreach;
- talk to 10 possible customers.

To build the MVP, ask the Software Engineer. It asks for your yes first.

**Standup.** Say *"how's the startup going?"* (or run `ultron startup --status`). Ultron also gives the standup every morning after the morning brief, and sends it to Telegram. When you finish one of your own steps, tell Ultron, for example *"the startup: I published the landing page"*, or run `ultron startup --done "published the landing page"`.

## 15. Presentations by voice

Say *"Ultron, make a 6-slide presentation on our launch plan"*. Ultron writes the slides, with titles, short bullets and speaker notes. It saves them in `Documents\Ultron Presentations` and opens the file. Name a format if you want a different one:

| Say | You get | Made with (MIT) |
|---|---|---|
| (nothing) or "PowerPoint" | `.pptx`, opens in PowerPoint, Google Slides, Keynote | [python-pptx](https://github.com/scanny/python-pptx) |
| "as web slides" | one `.html` file, opens in the browser (needs internet for the reveal.js files) | [reveal.js](https://github.com/hakimel/reveal.js) |
| "as Marp" | `.marp.md`; `npx @marp-team/marp-cli file.marp.md --pptx` turns it into PowerPoint or PDF | [Marp](https://github.com/marp-team/marp) |
| "as Slidev" | `.slides.md`; `npx @slidev/cli file.slides.md` presents it | [Slidev](https://github.com/slidevjs/slidev) |

[PptxGenJS](https://github.com/gitbrent/PptxGenJS) makes the same `.pptx` files from JavaScript. Ultron's backend is Python, so python-pptx does that job here.
