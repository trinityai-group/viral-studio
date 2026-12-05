#!/usr/bin/env python3
"""Free reel engine: real photos -> moving 9:16 reel (ffmpeg only, no credits).

  reel.py --page <page-dir> --photos a.jpg,b.jpg,c.jpg [--title "..."] [--seconds 4]
          [--music track.mp3] [--logo logo.png] [--font font.ttf]

Each photo gets one camera move (push in, pull out, drift left, drift right, in rotation),
clips are joined with short crossfades, an optional title sits on the first 2.5 s, an optional
logo sits in a corner the whole time. Output: <page>/reels/<nn>/reel.mp4 + cover.jpg + meta.json.
Music is optional: for Instagram add trending audio in the app instead.
"""
import argparse, json, pathlib, shutil, subprocess, sys, tempfile

W, H, FPS = 1080, 1920, 30
FADE = 0.5
MOVES = ["in", "out", "left", "right"]
DEFAULT_FONT = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"


def move_filter(kind: str, frames: int) -> str:
    # Render on a 2x canvas, then zoompan down to 1080x1920 for smooth sub-pixel motion.
    base = f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},setsar=1"
    step = 0.18 / frames
    if kind == "in":
        z, x, y = f"1+{step}*on", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif kind == "out":
        z, x, y = f"1.18-{step}*on", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif kind == "left":
        z, x, y = "1.15", f"(iw-iw/zoom)*(1-on/{frames})", "ih/2-(ih/zoom/2)"
    else:
        z, x, y = "1.15", f"(iw-iw/zoom)*(on/{frames})", "ih/2-(ih/zoom/2)"
    return f"{base},zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={W}x{H}:fps={FPS},format=yuv420p"


def render_title(text: str, font: str, dest: pathlib.Path):
    """Title card as a PNG (this ffmpeg build has no drawtext). Pillow, else ImageMagick."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        f = ImageFont.truetype(font, 64)
        words, lines, cur = text.split(), [], ""
        for w in words:  # wrap to ~880 px
            t = (cur + " " + w).strip()
            if f.getlength(t) > 880 and cur:
                lines.append(cur); cur = w
            else:
                cur = t
        lines.append(cur)
        lh = 80
        bw = int(max(f.getlength(l) for l in lines)) + 72
        bh = lh * len(lines) + 48
        img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=28, fill=(0, 0, 0, 120))
        for i, l in enumerate(lines):
            d.text(((bw - f.getlength(l)) / 2, 24 + i * lh), l, font=f, fill=(255, 255, 255, 255))
        img.save(dest)
    except ImportError:
        run(["magick", "-background", "#00000078", "-fill", "white", "-font", font, "-pointsize", "64",
             "-size", "880x", "-gravity", "center", f"caption:{text}", "-bordercolor", "#00000078",
             "-border", "36", str(dest)])


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit("ffmpeg failed:\n" + p.stderr[-1500:])


def next_reel_dir(page: pathlib.Path) -> pathlib.Path:
    reels = page / "reels"
    reels.mkdir(exist_ok=True)
    nums = [int(d.name) for d in reels.iterdir() if d.is_dir() and d.name.isdigit()]
    d = reels / f"{(max(nums) + 1) if nums else 1:02d}"
    d.mkdir()
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--page", required=True)
    ap.add_argument("--photos", required=True, help="comma list; relative paths resolve inside <page>/photos")
    ap.add_argument("--title", default="")
    ap.add_argument("--seconds", type=float, default=4.0)
    ap.add_argument("--music", default="")
    ap.add_argument("--logo", default="")
    ap.add_argument("--font", default=DEFAULT_FONT)
    a = ap.parse_args()

    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not installed")
    page = pathlib.Path(a.page).expanduser().resolve()
    photos = []
    for p in [s.strip() for s in a.photos.split(",") if s.strip()]:
        f = pathlib.Path(p).expanduser()
        if not f.is_absolute():
            f = page / "photos" / p
        if not f.is_file():
            sys.exit(f"photo not found: {f}")
        photos.append(f)
    if not 1 <= len(photos) <= 12:
        sys.exit("use 1 to 12 photos")

    out = next_reel_dir(page)
    frames = int(a.seconds * FPS)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        clips = []
        for i, f in enumerate(photos):
            c = tmp / f"c{i}.mp4"
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(f), "-vf", move_filter(MOVES[i % 4], frames),
                 "-frames:v", str(frames), "-r", str(FPS), "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", str(c)])
            clips.append(c)

        # crossfade chain
        inputs, chain, last, offset = [], [], "0:v", 0.0
        for c in clips:
            inputs += ["-i", str(c)]
        for i in range(1, len(clips)):
            offset += a.seconds - FADE
            lbl = f"x{i}"
            chain.append(f"[{last}][{i}:v]xfade=transition=fade:duration={FADE}:offset={offset:.3f}[{lbl}]")
            last = lbl
        vlabel = last
        extra_in = []
        if a.logo:
            logo = pathlib.Path(a.logo).expanduser()
            if logo.is_file():
                li = len(clips)
                extra_in += ["-i", str(logo)]
                chain.append(f"[{li}:v]scale=180:-1[lg];[{vlabel}][lg]overlay=W-w-48:72[lgo]")
                vlabel = "lgo"
        if a.title:
            tpng = tmp / "title.png"
            render_title(a.title, a.font, tpng)
            ti = len(clips) + (1 if extra_in else 0)
            extra_in += ["-i", str(tpng)]
            chain.append(f"[{vlabel}][{ti}:v]overlay=(W-w)/2:H*0.70:enable='lt(t,2.5)'[tt]")
            vlabel = "tt"
        total = a.seconds * len(clips) - FADE * (len(clips) - 1)
        cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, *extra_in]
        if a.music:
            cmd += ["-i", str(pathlib.Path(a.music).expanduser())]
        fc = ";".join(chain) if chain else f"[0:v]null[v0]"
        if not chain:
            vlabel = "v0"
        cmd += ["-filter_complex", fc, "-map", f"[{vlabel}]"]
        if a.music:
            mi = len(clips) + len(extra_in) // 2
            cmd += ["-map", f"{mi}:a", "-af", f"afade=t=out:st={max(total-1.5,0):.2f}:d=1.5", "-c:a", "aac", "-b:a", "192k"]
        cmd += ["-t", f"{total:.3f}", "-c:v", "libx264", "-crf", "19", "-preset", "medium",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out / "reel.mp4")]
        run(cmd)

    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.6", "-i", str(out / "reel.mp4"), "-frames:v", "1",
         "-q:v", "3", str(out / "cover.jpg")])
    meta = {"photos": [str(p) for p in photos], "title": a.title, "seconds": round(total, 2),
            "music_baked": bool(a.music), "note": "Instagram: add trending audio in the app at upload."}
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    if not (out / "caption.txt").exists():
        (out / "caption.txt").write_text((a.title or "") + "\n\n")
    print(json.dumps({"reel": str(out / "reel.mp4"), "cover": str(out / "cover.jpg"), "seconds": round(total, 2)}))


if __name__ == "__main__":
    main()
