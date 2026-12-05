#!/usr/bin/env python3
"""Free Instagram handle pre-check (no Apify, no key). Uses Instaloader.

  free_username_check.py name1,name2,...   [--out results.json]

Verdicts:
  taken      - a public profile exists (certain)
  maybe-free - no public profile found. NOT a guarantee: Instagram also blocks
               deleted/banned/reserved handles. Confirm in the Instagram app at signup.
  error      - rate-limited or network error; try again later.
"""
import json, sys, time, pathlib
try:
    import instaloader
except ImportError:
    sys.exit("instaloader missing: run with ~/projects/trinity-dash/tools/.venv-social/bin/python")

args = [a for a in sys.argv[1:] if not a.startswith("--")]
out = None
if "--out" in sys.argv:
    out = pathlib.Path(sys.argv[sys.argv.index("--out") + 1])
    args = [a for a in args if a != str(out)]
if not args:
    sys.exit(__doc__)
handles = [h.strip().lstrip("@").lower() for h in ",".join(args).split(",") if h.strip()]
L = instaloader.Instaloader(quiet=True, download_pictures=False, download_videos=False,
                            download_video_thumbnails=False, save_metadata=False)
res = []
for i, h in enumerate(handles):
    try:
        instaloader.Profile.from_username(L.context, h)
        v = "taken"
    except instaloader.exceptions.ProfileNotExistsException:
        v = "maybe-free"
    except Exception as e:
        v = "error"
    res.append({"handle": h, "verdict": v})
    print(f"{v:11} @{h}", flush=True)
    if i < len(handles) - 1:
        time.sleep(2)  # polite; avoid rate limits
if out:
    out.write_text(json.dumps(res, indent=2))
print("\nmaybe-free = no public profile. Confirm in the Instagram app before relying on it.")
