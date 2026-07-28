---
name: news-motion-video
description: Turn a short written news story into a polished 20-30s motion-news video (1920x1080+) with an animated chyron, open-license imagery, English narration, ducked music, burned subtitles, and a branded follow end card. Use when a user supplies a news story or script plus an account logo and handle and wants a finished MP4 for a news-style social account. Trigger on requests like "make a news short from this story", "turn this into a 30-second news clip", "motion-news video with our logo". Do NOT use for long-form video, non-news product ads (use a generic video skill), or when the user only wants a script or a voiceover with no video.
---

# News motion video

Produce a broadcast-style short from a written story. The output must be accurate to the source, legally clean on every asset, and readable on a phone.

## What you need from the user before starting

Required: the story or script, the account logo (image file), and the handle (e.g. `@DailyNews`).
Optional, with sensible defaults: preferred voice, visual style, aspect ratio (default 16:9), brand colors/fonts, target duration (default 25s).

If the logo, handle, or a licensed font is missing, ask once, briefly. Do not invent a logo or scrape one.

## Hard rules (do not skip)

1. **Accuracy over flash.** The headline and narration must not add facts, quotes, causes, or numbers that aren't in the source. If the story is thin, keep the video short rather than padding it. Never attribute invented quotes to real people.
2. **Media must be legally reusable.** Only pull from the allow-listed open sources below, or from files the user supplied. Never scrape arbitrary news photos, stills from articles, screenshots, stock sites you don't have a license for, or anything behind a paywall. Record source + license for every external asset. If you cannot verify rights, do not use the asset silently — flag it.
3. **No irrelevant filler footage.** Every clip must relate to the story. A generic city-at-night loop over a story about a court ruling is not acceptable.
4. **This produces news about real events using the user's own brand.** That's fine. What's not fine is impersonating another outlet's identity or presenting opinion as fact.

## Runtime requirements

This Skill shells out to **FFmpeg** (validated on 6.1) and a **TTS** provider, and needs outbound network to the media/TTS sources. Confirm availability first:

```bash
ffmpeg -version | head -1 || echo "MISSING: ffmpeg"
```

If FFmpeg is missing, stop and tell the user to install it (`apt install ffmpeg`, `brew install ffmpeg`, or bundle `ffmpeg-static`). Nothing else in this Skill works without it.

## Workflow

Work in a scratch dir (e.g. `./work/`). Keep a single `production.json` (see `templates/production.schema.json`) as the source of truth — every later step reads and updates it, so a re-render never means re-doing earlier steps.

### 1. Condense the story
Extract the one central news point. Write one headline: short (aim ≤ 8 words for chyron readability), accurate, specific, no clickbait that overstates the story. Write it to `production.json.headline`. Show the headline to the user before rendering — this is the cheapest place to catch an accuracy problem.

### 2. Write the narration
55-80 words for a 20-30s read at a natural news pace (~2.7 words/sec). Lead with the news point; don't bury it. Plain declarative sentences that a TTS voice reads cleanly (avoid parentheticals and long subordinate clauses). Save as `voiceover_script`.

### 3. Source visuals (open-license only)
Pick 3-6 assets that actually depict the story's subject, location, or people. Prefer these sources, all of which expose machine-readable license data:

- **Wikimedia Commons** (`https://commons.wikimedia.org/w/api.php`) — filter to PD / CC0 / CC BY / CC BY-SA and capture the `extmetadata` license + artist fields.
- **Openverse API** (`https://api.openverse.org/v1/images/`) — returns `license`, `license_version`, `source`, `attribution` per result.
- **NASA, U.S. federal agencies, and other government archives** — mostly public domain; still record the page URL.
- **User-supplied footage** — treat as licensed by the user; note "user-supplied" as the source.

For each asset, download it into `work/assets/` and append a scene to `production.json.scenes` with `source`, `license`, `attribution`, and `rights_verified: true`. If a result's license is unclear or "all rights reserved", **discard it** — do not set `rights_verified: false` and use it anyway. `rights_verified: false` is only for edge cases the user explicitly asked to include; it forces a warning in the manifest.

Maps and simple data graphics you generate yourself (e.g. an SVG locator map from open basemap tiles with a compatible license) are fine and count as self-produced.

### 4. Pick music
Royalty-free, news-appropriate bed. Use music the user supplied, or a track from a source whose license permits this use (e.g. a CC0 library). Record `bgm_source` and `bgm_license`. Keep it understated unless the story genuinely calls for tension. The renderer ducks it automatically (see step 7).

### 5. Generate narration (TTS)
Produce a clear, authoritative English read as `work/voice.mp3`. Any of these work depending on what's available in the runtime:
- **edge-tts** (free Microsoft neural voices, e.g. `en-US-GuyNeural`, `en-US-AriaNeural`) — good default, but it's an unofficial endpoint, so treat it as best-effort and have a fallback.
- A cloud TTS the user has credentials for (OpenAI, ElevenLabs, Azure, Google) — higher quality, needs a key.

Capture word/sentence timings from the TTS response so subtitles line up exactly. Set the voice pace so the read lands inside the target duration; if it runs long, tighten the script (step 2), don't speed up the audio past natural.

### 6. Build subtitles
From the timings, write `work/subs.srt`: sentence-level cues, ≤ ~42 chars/line, ≤ 2 lines, no cue shorter than ~1s. This SRT is both burned into the video (step 7) **and** delivered as a separate output — do not delete it. Highlight a word only when it aids comprehension; default to clean, unstyled cues.

### 7. Render
Point `production.json` at the voice, bgm, subtitle file, logo, and scenes, then run the renderer:

```bash
python3 scripts/render_news_video.py work/production.json
```

`scripts/render_news_video.py` builds one FFmpeg `filter_complex` that:
- applies a Ken Burns **zoompan** to each still and trims/scales each video clip to the canvas,
- joins scenes with **xfade** transitions (default 0.5s),
- draws the **animated chyron** — a translucent lower-third bar, the headline fading up, and the logo sliding in from the left,
- ends on a **branded end card**: the handle plus a pulsing "FOLLOW" pill, held ~3s so it's readable,
- **burns the subtitles** with a high-contrast style and safe bottom margin,
- normalizes the **voice** to -16 LUFS and **ducks the music under it** with `sidechaincompress` so every word stays clear,
- encodes H.264 / AAC at 1920×1080, 30fps.

For 9:16 or 1:1, set `aspect` and adjust the canvas constants at the top of the script.

All of these filter patterns are validated on FFmpeg 6.1. If the runtime has an older FFmpeg, `xfade` (4.3+) and `sidechaincompress` are the two to check first.

### 8. Write the deliverables manifest
Assemble the source/license list and any warnings.

## Outputs (deliver all of these)

- **`final.mp4`** — the finished video, ≥ 1920×1080.
- **`headline.txt`** — the final headline.
- **`voiceover.txt`** — the narration script as read.
- **`subs.srt`** — the subtitle file.
- **`production.json`** — the editable structured project file for re-renders.
- **`SOURCES.md`** — every visual and music asset with its source URL, license, and required attribution.
- **A rights warning** — if any asset has `rights_verified: false`, state plainly at the top of `SOURCES.md` and in your chat reply which assets are unverified and that the user must confirm rights before publishing.

## Known limitations (tell the user when relevant)

- FFmpeg motion graphics are clean and readable but not After Effects. "Artistic animated chyron" here means a professional slide/fade lower-third, not particle work or 3D. For richer motion, render the chyron/end card as an HTML/SVG animation to a PNG sequence and overlay it — that needs a headless browser in the runtime.
- Music ducking is dynamic (sidechain) but assumes the voice and bed are separate files; it can't un-mix a track that already has music baked in.
- TTS quality and voice options depend on the provider available at runtime; edge-tts is free but unofficial and can break without notice.
- License metadata is only as good as the source's API. Wikimedia/Openverse are reliable; always keep the recorded URL so a human can re-check.
- This Skill composites; it does not fact-check. Accuracy is bounded by the source story you're given.
