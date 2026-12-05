#!/usr/bin/env python3
"""Trinity explainer reel: parallax scenes (from motion.py) + premium animated text cards.

  explainer.py --spec spec.json --out reel.mp4

spec.json:
{ "brand": "membrane", "music": "track.mp3", "logo": "logo.png",
  "fonts": {"serif": ".../playfair-800.ttf", "sans": ".../inter-500.ttf", "bold": ".../inter-700.ttf"},
  "scenes": [ {"clip": "s1.mp4", "kicker": "ROOFING 101", "title": ["What is ", "TPO?"],
               "sub": "...", "chips": ["Flexible", "Welded"], "cta": null}, ... ] }

Each scene: the card drops in from above with a soft overshoot, chips pop up one after another,
everything fades out before the cut. The last scene can carry a gold CTA pill + URL.
Text is rendered with Pillow (this ffmpeg has no drawtext) and animated in ffmpeg overlays.
"""
import argparse, json, pathlib, subprocess, tempfile

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
GOLD, CREAM, GREY = (199, 168, 107), (244, 236, 221), (205, 200, 190)


def font(path, size):
    return ImageFont.truetype(path, size)


def wrap(d, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def card_png(sc, F, dest):
    """Frosted dark card with gold border: kicker, two-tone serif title, sub line."""
    pad, maxw = 54, W - 2 * 70 - 2 * 54
    tmp = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(tmp)
    fk, ft, fs = font(F["bold"], 30), font(F["serif"], 74), font(F["sans"], 36)
    a, b = sc["title"]
    a, b = a.strip(), b.strip()
    tl = wrap(d, a + " " + b, ft, maxw)
    sl = wrap(d, sc.get("sub", ""), fs, maxw)
    h = pad + 44 + len(tl) * 88 + 18 + len(sl) * 50 + pad
    cw = W - 140
    img = Image.new("RGBA", (cw, h), (0, 0, 0, 0))
    m = Image.new("L", (cw, h), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, cw - 1, h - 1], 38, fill=255)
    bg = Image.new("RGBA", (cw, h), (12, 14, 18, 196))
    sheen = Image.new("RGBA", (cw, h), (0, 0, 0, 0)); sd = ImageDraw.Draw(sheen)
    for i in range(h):
        sd.line([(0, i), (cw, i)], fill=(255, 255, 255, int(22 * max(0, 1 - i / (h * 0.55)))))
    bg = Image.alpha_composite(bg, sheen)
    img.paste(bg, (0, 0), m)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([1, 1, cw - 2, h - 2], 38, outline=GOLD + (150,), width=2)
    y = pad
    d.text((pad, y), sc["kicker"], font=fk, fill=GOLD, spacing=0)
    y += 44 + 6
    # two-tone title: words from part A in cream, part B in gold, wrapped together
    idx = 0
    for line in tl:
        x = pad
        for w in line.split(" "):
            col = CREAM if idx < len(a.split()) else GOLD
            d.text((x, y), w, font=ft, fill=col)
            x += d.textlength(w + " ", font=ft); idx += 1
        y += 88
    y += 18
    for line in sl:
        d.text((pad, y), line, font=fs, fill=GREY); y += 50
    img.save(dest)
    return img.size


def chip_png(text, F, dest):
    f = font(F["bold"], 30)
    w = int(ImageDraw.Draw(Image.new("RGBA", (1, 1))).textlength(text, font=f)) + 64
    img = Image.new("RGBA", (w, 70), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, 69], 35, fill=(199, 168, 107, 235))
    d.text((32, 17), text, font=f, fill=(20, 18, 14))
    img.save(dest)
    return img.size


def cta_png(text, url, F, dest):
    f, fu = font(F["sans"], 38), font(F["bold"], 34)
    w = W - 220
    img = Image.new("RGBA", (w, 190), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    for i in range(110):   # dark → gold pill gradient
        c = tuple(int(30 + (v - 30) * i / 110) for v in GOLD)
    d.rounded_rectangle([0, 0, w - 1, 109], 55, fill=(60, 48, 26, 235), outline=(214, 183, 120), width=3)
    tw = d.textlength(text, font=f); d.text(((w - tw) / 2, 30), text, font=f, fill=(255, 255, 255))
    uw = d.textlength(url, font=fu); d.text(((w - uw) / 2, 138), url, font=fu, fill=(255, 255, 255))
    img.save(dest)
    return img.size


def topbar_png(logo, F, dest):
    img = Image.new("RGBA", (W, 200), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    grad = Image.new("RGBA", (W, 200)); gd = ImageDraw.Draw(grad)
    for i in range(200):
        gd.line([(0, i), (W, i)], fill=(0, 0, 0, int(130 * (1 - i / 200))))
    img = Image.alpha_composite(img, grad); d = ImageDraw.Draw(img)
    f = font(F["sans"], 27)
    x = 60
    for ch in "MEMBRANE ROOFING SYSTEMS":
        d.text((x, 78), ch, font=f, fill=(255, 255, 255)); x += d.textlength(ch, font=f) + 6
    if logo:
        lg = Image.open(logo).convert("RGBA"); lg.thumbnail((104, 104))
        img.alpha_composite(lg, (W - 60 - lg.width, 48))
    img.save(dest)


def ease_drop(t0, y_end, rise=260, dur=0.6):
    """y for an overlay that drops in at t0 with a soft overshoot (easeOutBack)."""
    p = f"min(max((t-{t0})/{dur},0),1)"
    e = f"(1+2.70158*pow({p}-1,3)+1.70158*pow({p}-1,2))"
    return f"{y_end}-(1-{e})*{rise}"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--spec", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    S = json.loads(pathlib.Path(a.spec).read_text()); F = S["fonts"]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        topbar_png(S.get("logo"), F, tmp / "top.png")
        parts = []
        for i, sc in enumerate(S["scenes"]):
            dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", sc["clip"]],
                                       capture_output=True, text=True).stdout.strip())
            cw, ch = card_png(sc, F, tmp / f"c{i}.png")
            inputs = ["-i", sc["clip"], "-loop", "1", "-t", str(dur), "-i", str(tmp / "top.png"),
                      "-loop", "1", "-t", str(dur), "-i", str(tmp / f"c{i}.png")]
            y_card = H - ch - 300 if not sc.get("cta") else 520
            out_t = dur - 0.45
            fl = [f"[1]format=rgba[top]", f"[0][top]overlay=0:0[v0]",
                  f"[2]format=rgba,fade=in:st=0.25:d=0.35:alpha=1,fade=out:st={out_t}:d=0.35:alpha=1[cd]",
                  f"[v0][cd]overlay=70:'{ease_drop(0.25, y_card)}':eval=frame[v1]"]
            last, n = "v1", 3
            chips = sc.get("chips", [])
            if chips:
                cx = 70
                for k, txt in enumerate(chips):
                    w, _ = chip_png(txt, F, tmp / f"ch{i}_{k}.png")
                    inputs += ["-loop", "1", "-t", str(dur), "-i", str(tmp / f"ch{i}_{k}.png")]
                    t0 = 0.75 + k * 0.22
                    yc = y_card + ch + 28 if not sc.get("cta") else y_card - 100
                    fl += [f"[{n}]format=rgba,fade=in:st={t0}:d=0.25:alpha=1,fade=out:st={out_t}:d=0.35:alpha=1[k{n}]",
                           f"[{last}][k{n}]overlay={cx}:'{ease_drop(t0, yc, rise=-80, dur=0.45)}':eval=frame[v{n}]"]
                    last = f"v{n}"; cx += w + 18; n += 1
            if sc.get("cta"):
                cw2, chh = cta_png(sc["cta"]["text"], sc["cta"]["url"], F, tmp / f"cta{i}.png")
                inputs += ["-loop", "1", "-t", str(dur), "-i", str(tmp / f"cta{i}.png")]
                fl += [f"[{n}]format=rgba,fade=in:st=1.0:d=0.35:alpha=1[ct]",
                       f"[{last}][ct]overlay={(W - cw2) // 2}:'{ease_drop(1.0, y_card + ch + 60, rise=-120)}':eval=frame[v{n}]"]
                last = f"v{n}"; n += 1
            fl += [f"[{last}]format=yuv420p[out]"]
            part = tmp / f"p{i}.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fl), "-map", "[out]",
                            "-t", str(dur), "-r", str(FPS), "-c:v", "libx264", "-crf", "18", "-preset", "medium", str(part)], check=True)
            parts.append((part, dur))
        # join with short crossfades
        XF = 0.35
        inputs, fl, off, prev = [], [], 0.0, "0:v"
        for k, (p, d) in enumerate(parts):
            inputs += ["-i", str(p)]
        for k in range(1, len(parts)):
            off += parts[k - 1][1] - XF
            fl.append(f"[{prev}][{k}:v]xfade=transition=fade:duration={XF}:offset={off:.3f}[x{k}]")
            prev = f"x{k}"
        total = sum(d for _, d in parts) - XF * (len(parts) - 1)
        cmd = ["ffmpeg", "-v", "error", "-y", *inputs]
        if S.get("music"):
            cmd += ["-i", S["music"]]
            fl.append(f"[{len(parts)}:a]atrim=0:{total},afade=t=in:d=0.6,afade=t=out:st={total - 1.2}:d=1.2,volume=0.8[a]")
        cmd += ["-filter_complex", ";".join(fl), "-map", f"[{prev}]"]
        if S.get("music"):
            cmd += ["-map", "[a]", "-c:a", "aac", "-b:a", "160k"]
        cmd += ["-c:v", "libx264", "-crf", "20", "-preset", "medium", "-movflags", "+faststart", "-t", f"{total:.3f}", a.out]
        subprocess.run(cmd, check=True)
    print(json.dumps({"video": a.out, "seconds": round(total, 2)}))


if __name__ == "__main__":
    main()
