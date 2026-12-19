# Running jarvis-auto on a Windows 11 laptop

This repo is [OpenUltron](https://github.com/codeWithNitish01/OpenUltron) (Apache-2.0, see `LICENSE` and `NOTICE`).
The only thing removed is the 77 MB macOS Ollama binary, which a Windows laptop never uses.

## 1. Install (once)

1. Install [Git](https://git-scm.com/download/win), then clone this repo and open the folder.
2. Double-click **`Setup Ultron.cmd`**. It installs uv and Node.js (via winget) if they are missing, then the Python and frontend dependencies.
3. Get a free key at [build.nvidia.com](https://build.nvidia.com) and follow README steps 3 and 4 (the free model router).
4. Put your keys in `C:\Users\<you>\.openjarvis\cloud-keys.env`. That file is outside the repo, so it is never committed. See README "Keys".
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
