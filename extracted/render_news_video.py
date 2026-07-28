#!/usr/bin/env python3
"""
render_news_video.py — assemble a 20-30s motion-news clip with FFmpeg.

This is the load-bearing renderer for the news-motion-video Skill. It reads a
production.json (see templates/production.schema.json) and emits a single
FFmpeg filter_complex command. Every filter pattern used here (zoompan Ken
Burns on stills, xfade transitions, an animated chyron via drawbox+drawtext+
overlay, burned styled subtitles, and BGM ducked under the voice with
sidechaincompress) has been validated on FFmpeg 6.1.

It does NOT source media, write scripts, or synth narration — those are
separate steps the SKILL.md orchestrates. This step only composites assets
that already exist on disk.

Usage:
    python3 render_news_video.py production.json
"""
import json
import subprocess
import sys
from pathlib import Path

W, H, FPS = 1920, 1080, 30
XFADE = 0.5            # seconds of overlap between scenes
CHYRON_IN = 0.3        # when the chyron starts appearing
CHYRON_FADE = 0.4      # fade/slide duration


def esc_text(s: str) -> str:
    """Escape a string for use inside an FFmpeg drawtext text= field."""
    return (
        s.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\u2019")   # curly apostrophe avoids quoting hell
        .replace("%", "\\%")
    )


def esc_path(p: str) -> str:
    """Escape a path for the subtitles= filter (Windows drive colons etc.)."""
    return p.replace("\\", "/").replace(":", "\\\\:")


def build(prod: dict):
    scenes = prod["scenes"]
    font = prod.get("font_file", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    chyron = prod.get("chyron", {})
    audio = prod.get("audio", {})
    subs = prod.get("subtitle_file")
    out = prod["output_path"]

    inputs, filters, labels = [], [], []
    idx = 0

    # ---- scenes -> normalized 1920x1080@30 segments ----
    for s in scenes:
        dur = float(s["duration"])
        if s["type"] == "image":
            inputs += ["-loop", "1", "-t", f"{dur}", "-i", s["path"]]
            frames = int(round(dur * FPS))
            # zoom in or out (Ken Burns); pan holds centre
            if s.get("kenburns", "in") == "out":
                z = f"z='1.4-on*{0.4/frames:.6f}'"
            else:
                z = f"z='min(zoom+{0.4/frames:.6f},1.4)'"
            filters.append(
                f"[{idx}:v]scale=2400:-1,zoompan={z}:d={frames}:"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},"
                f"setpts=PTS-STARTPTS[s{idx}]"
            )
        elif s["type"] == "endcard":
            handle = esc_text(s.get("handle", prod.get("handle", "@DailyNews")))
            bg = s.get("bg_color", "0x0d1117")
            inputs += ["-f", "lavfi", "-t", f"{dur}",
                       "-i", f"color=c={bg}:s={W}x{H}:r={FPS}"]
            # handle + a pulsing "Follow" pill drawn with two boxes and text
            filters.append(
                f"[{idx}:v]drawtext=fontfile='{font}':text='{handle}':"
                f"fontcolor=white:fontsize=88:x=(w-tw)/2:y=380:"
                f"alpha='min(t/0.4,1)',"
                f"drawbox=x=(iw-460)/2:y=560:w=460:h=120:color=0xE60023@0.95:t=fill:"
                f"enable='gte(t,0.4)',"
                f"drawtext=fontfile='{font}':text='FOLLOW':fontcolor=white:"
                f"fontsize=56:x=(w-tw)/2:y=592:"
                f"alpha='if(lt(t,0.4),0,0.75+0.25*sin(6*(t-0.4)))':"
                f"enable='gte(t,0.4)',format=yuv420p,setpts=PTS-STARTPTS[s{idx}]"
            )
        else:  # video clip
            start, end = s.get("in", 0), s.get("in", 0) + dur
            inputs += ["-i", s["path"]]
            filters.append(
                f"[{idx}:v]trim=start={start}:end={end},setpts=PTS-STARTPTS,"
                f"scale={W}:{H}:force_original_aspect_ratio=decrease,"
                f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,fps={FPS},"
                f"format=yuv420p,setsar=1[s{idx}]"
            )
        labels.append((f"s{idx}", dur))
        idx += 1

    n_scene_inputs = idx  # audio/logo inputs start after scenes

    # ---- xfade chain ----
    cur, acc = labels[0][0], labels[0][1]
    for i in range(1, len(labels)):
        nxt, ndur = labels[i]
        offset = max(acc - XFADE, 0)
        trans = scenes[i].get("transition", "fade")
        out_lbl = f"xf{i}"
        filters.append(
            f"[{cur}][{nxt}]xfade=transition={trans}:duration={XFADE}:"
            f"offset={offset:.3f}[{out_lbl}]"
        )
        cur = out_lbl
        acc = acc + ndur - XFADE
    total = acc
    filters.append(f"[{cur}]format=yuv420p[base]")

    # ---- animated chyron (logo slides in, headline bar fades up) ----
    stage = "base"
    if chyron.get("headline"):
        head = esc_text(chyron["headline"].upper())
        filters.append(
            f"[{stage}]drawbox=x=0:y=880:w={W}:h=150:color=black@0.55:t=fill:"
            f"enable='gte(t,{CHYRON_IN})'[cbar]"
        )
        filters.append(
            f"[cbar]drawtext=fontfile='{font}':text='{head}':fontcolor=white:"
            f"fontsize=54:x=200:y=935:"
            f"alpha='if(lt(t,{CHYRON_IN}),0,min((t-{CHYRON_IN})/{CHYRON_FADE},1))':"
            f"enable='gte(t,{CHYRON_IN})'[ctxt]"
        )
        stage = "ctxt"
        if chyron.get("logo"):
            inputs += ["-i", chyron["logo"]]
            logo_idx = idx
            idx += 1
            filters.append(f"[{logo_idx}:v]scale=110:110[lg]")
            filters.append(
                f"[{stage}][lg]overlay="
                f"x='40-160*(1-min(max((t-{CHYRON_IN})/{CHYRON_FADE},0),1))':"
                f"y=905:enable='gte(t,{CHYRON_IN})'[clogo]"
            )
            stage = "clogo"

    # ---- burned subtitles ----
    if subs:
        style = ("FontName=DejaVu Sans,Fontsize=22,PrimaryColour=&H00FFFFFF,"
                 "Outline=2,Shadow=1,MarginV=60")
        filters.append(f"[{stage}]subtitles={esc_path(subs)}:force_style='{style}'[vid]")
        stage = "vid"
    else:
        filters.append(f"[{stage}]copy[vid]")

    # ---- audio: voice + ducked bgm ----
    voice, bgm = audio.get("voice"), audio.get("bgm")
    a_out = None
    if voice:
        inputs += ["-i", voice]
        v_idx = idx
        idx += 1
        filters.append(
            f"[{v_idx}:a]loudnorm=I=-16:TP=-1.5:LRA=11,apad,asplit=2[vc1][vc2]"
        )
        if bgm:
            inputs += ["-i", bgm]
            b_idx = idx
            idx += 1
            filters.append(f"[{b_idx}:a]volume=0.5[bg]")
            filters.append(
                "[bg][vc2]sidechaincompress=threshold=0.05:ratio=12:"
                "attack=20:release=400[duck]"
            )
            filters.append(
                "[vc1][duck]amix=inputs=2:duration=first:dropout_transition=0[aout]"
            )
        else:
            filters.append("[vc1]acopy[aout]")
        a_out = "aout"

    # ---- assemble command ----
    cmd = ["ffmpeg", "-y", *inputs,
           "-filter_complex", ";".join(filters),
           "-map", "[vid]"]
    if a_out:
        cmd += ["-map", f"[{a_out}]"]
    cmd += ["-t", f"{total:.3f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-r", str(FPS), "-s", f"{W}x{H}",
            "-c:a", "aac", "-b:a", "192k", out]
    return cmd, total


def main():
    prod = json.loads(Path(sys.argv[1]).read_text())
    cmd, total = build(prod)
    print(f"[render] target duration ~{total:.1f}s", file=sys.stderr)
    print(" ".join(f"'{c}'" if (" " in c or ";" in c) else c for c in cmd),
          file=sys.stderr)
    subprocess.run(cmd, check=True)
    print(f"[render] wrote {prod['output_path']}", file=sys.stderr)


if __name__ == "__main__":
    main()
