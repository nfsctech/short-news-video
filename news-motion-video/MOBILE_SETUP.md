# Making news videos from your iPhone

**Reality check:** an iPhone can't run the renderer (it needs ffmpeg + Python), and the "smart" parts — condensing the story, writing the script, choosing relevant photos, checking rights, editorial calls — are Claude. So the goal is **reach your Mac + Claude from your phone.** Your Mac does the work; the phone is the remote control. Your Mac must be **on and awake** while you use it.

## BEST: Claude Code Remote Control (first-party — no SSH/Tailscale)

Drive *this* Mac Claude session straight from the **Claude iOS app**. Works over
cellular; the Mac keeps its full local environment (ffmpeg, brand assets, scripts).

1. In Claude Code on the Mac, run `/mobile` to get the iOS app (or install **Claude**
   from the App Store and sign in with the same account).
2. On the Mac, start a remote-controllable session in this project:
   ```bash
   cd "~/Claude AI/Short News Video"
   claude --remote-control
   ```
3. In that terminal, **press spacebar** to show a QR code. On the iPhone, open the
   **Claude app → Code tab** and scan it (or open the printed session URL).
4. From anywhere: Claude app → Code → your session → paste a **story or link** →
   "make a news video." It renders on the Mac; you get a **push notification** when done,
   and can save the file from the app. Keep the Mac on and awake.

*Also first-party:* **Channels** lets you trigger a running session from **iMessage /
Telegram / Discord** — text it a story and Claude reacts. **Dispatch** (Claude Desktop
app) spawns a Code session from a phone message.

The SSH + Tailscale route below still works as a fallback, but Remote Control is simpler.

## Fallback setup: SSH + Tailscale (~20 min once)

### 1. Mac: turn on Remote Login (SSH)
System Settings → General → **Sharing** → toggle **Remote Login** ON.
Note it shows `ava@Avas-MacBook-Pro.local`.

### 2. Mac: keep it awake when you're away
System Settings → **Battery / Lock Screen** → set "turn display off" long, and enable
"Prevent automatic sleeping" (on power). Or install **Amphetamine** (free, App Store)
and keep a session running. (Terminal alternative: run `caffeinate -s`.)

### 3. Secure remote access with Tailscale (best — no port-forwarding)
- Install **Tailscale** on the **Mac** (tailscale.com/download) and sign in.
- Install **Tailscale** on the **iPhone** (App Store), sign in with the *same* account.
- Both devices are now on a private network reachable from anywhere (cellular too).
  The Mac gets a name like `avas-macbook-pro.tail-xxxx.ts.net`.

*(Same-Wi-Fi only? You can skip Tailscale and use the Mac's LAN address
`192.168.1.150` — but Tailscale is what makes it work "on the go" over cellular.)*

### 4. iPhone: install an SSH terminal
- **Blink Shell** (paid, best) or **Termius** (free tier is fine).
- Add a host: user `ava`, host = your Tailscale name (or `192.168.1.150` on Wi-Fi).
- Use an SSH key if you can; otherwise your Mac login password.

### 5. Use it
In the iPhone terminal:
```bash
ssh ava@<your-tailscale-name>
cd "~/Claude AI/Short News Video"
claude
```
Now you're talking to Claude exactly like on the desktop. Paste a **story or a link**
and say "make a news video." Claude sources media, writes the script, renders, and
flags rights — same as always. Brand logo, voice, outro, min-5-photos all apply.

### 6. Get the finished video onto your phone
While still SSH'd in, start the tiny local server:
```bash
python3 "news-motion-video/scripts/serve.py"
```
Then on the iPhone open **http://<your-tailscale-name>:8000** (or
`http://192.168.1.150:8000` on Wi-Fi) in Safari, tap into the project's
`deliverables` folder, and tap `final.mp4` → Share → **Save to Files / Photos**.
Ctrl-C in the terminal to stop the server.

*(Alternative: enable iCloud Drive on the Mac and have Claude copy finished videos
into an iCloud folder so they show up in the iPhone Files app automatically — ask
Claude to set that up once iCloud Drive is on.)*

## Alternative: Claude Code on the web (no Mac needed)
Push this `news-motion-video` folder (including `brand/`) to a **private GitHub repo**,
then use **Claude Code on the web** (claude.ai/code) from the phone browser. It runs in
a cloud environment — Claude installs `ffmpeg` + `pip install pillow edge-tts` at the
start of a session, clones your repo (brand assets included), and renders there. Trade-offs:
the environment is temporary (re-installs each session) and you download the video from
that session. Good as a no-Mac backup; the Mac path is faster day to day.

## What you can't do
- Render locally on the iPhone (no ffmpeg) — the Mac or a cloud env must do it.
- A one-tap "story in → video out" Shortcut *is* possible, but it would skip Claude's
  editorial judgment, media relevance, and rights checks — quality drops a lot. Keeping
  Claude in the loop from the terminal is the better trade.
