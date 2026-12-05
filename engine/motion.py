#!/usr/bin/env python3
"""Trinity Motion — Higgsfield-style camera presets on a REAL photo, free and local.

  motion.py --photo <file> --preset dolly_in [--seconds 4] [--aspect 9:16|1:1|16:9]
            [--logo logo.png] [--out <dir>]

1. depth map of the photo (Depth Anything V2 on the Mac GPU, cached per photo),
2. Blender flies the chosen camera path over the photo pushed into 3D by its depth,
3. ffmpeg joins the frames into an MP4 (H.264), optional logo in the top-left corner.
Prints one JSON line: {"video": ..., "cover": ..., "preset": ..., "seconds": ...}.
"""
import argparse, hashlib, json, pathlib, shutil, subprocess, sys, tempfile

ENGINE = pathlib.Path(__file__).resolve().parent
DEPTH_PY = pathlib.Path.home() / "projects/dalmeida-videos/.venv/bin/python"   # has torch + transformers
BLENDER = shutil.which("blender") or "/Applications/Blender.app/Contents/MacOS/Blender"
CACHE = pathlib.Path.home() / ".cache/trinity-motion"
PRESETS = ["dolly_in", "dolly_out", "crash_zoom", "dolly_zoom", "orbit_left", "orbit_right",
           "crane_up", "crane_down", "drone_push", "parallax_sway"]
ASPECTS = {"9:16": (1080, 1920), "1:1": (1080, 1080), "16:9": (1920, 1080), "4:5": (1080, 1350)}


def run(cmd, **kw):
    p = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if p.returncode != 0:
        raise SystemExit(f"failed: {' '.join(map(str, cmd[:3]))}\n{(p.stderr or p.stdout)[-800:]}")
    return p


def depth_for(photo: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    """Depth map + the resized photo it matches, cached by the photo's content."""
    CACHE.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha1(photo.read_bytes()).hexdigest()[:16]
    d, p = CACHE / f"{h}_depth.png", CACHE / f"{h}_photo.jpg"
    if not (d.exists() and p.exists()):
        if not DEPTH_PY.exists():
            raise SystemExit(f"depth model environment missing: {DEPTH_PY}")
        run([str(DEPTH_PY), str(ENGINE / "depth_one.py"), str(photo), str(d)], timeout=600)
    return p, d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--photo", required=True)
    ap.add_argument("--preset", default="dolly_in", choices=PRESETS)
    ap.add_argument("--seconds", type=float, default=4.0)
    ap.add_argument("--aspect", default="9:16", choices=list(ASPECTS))
    ap.add_argument("--logo")
    ap.add_argument("--out", default=".")
    a = ap.parse_args()

    photo = pathlib.Path(a.photo).expanduser().resolve()
    out = pathlib.Path(a.out).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    W, H = ASPECTS[a.aspect]
    frames = max(30, min(300, round(a.seconds * 30)))
    p, d = depth_for(photo)

    with tempfile.TemporaryDirectory() as tmp:
        run([BLENDER, "-b", "-P", str(ENGINE / "motion_shot.py"), "--", str(p), str(d), tmp,
             a.preset, str(frames), str(W), str(H)], timeout=1800)
        video = out / f"{photo.stem}-{a.preset}-{a.aspect.replace(':', 'x')}.mp4"
        cmd = ["ffmpeg", "-v", "error", "-y", "-framerate", "30", "-i", f"{tmp}/f_%04d.jpg"]
        if a.logo and pathlib.Path(a.logo).exists():
            lw = round(W * 0.2)
            cmd += ["-i", a.logo, "-filter_complex",
                    f"[1]scale={lw}:-1[l];[0][l]overlay=x={round(W*0.05)}:y={round(H*0.04)},format=yuv420p"]
        else:
            cmd += ["-vf", "format=yuv420p"]
        cmd += ["-c:v", "libx264", "-crf", "18", "-preset", "medium", "-movflags", "+faststart", str(video)]
        run(cmd, timeout=600)
    cover = video.with_suffix(".jpg")
    run(["ffmpeg", "-v", "error", "-y", "-ss", str(a.seconds / 2), "-i", str(video), "-frames:v", "1", str(cover)])
    print(json.dumps({"video": str(video), "cover": str(cover), "preset": a.preset, "seconds": frames / 30}))


if __name__ == "__main__":
    main()
