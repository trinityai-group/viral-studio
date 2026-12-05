# Trinity Viral Studio

Our own Instagram page builder (written from scratch, owned by Trinity). Free: no credits, no paid APIs.

```bash
viralstudio                 # studio on http://127.0.0.1:8790, pages in ~/projects/viral-pages
viralstudio reel <page> a.jpg,b.jpg --title "..."
viralstudio username a,b,c  # free handle pre-check (Instaloader)
viralstudio list | doctor
```

- `server.py` — stdlib server, localhost only, same-origin POSTs only. Pages, photo upload, handle check,
  reel build, caption save, profile preview (`/preview/<page>`), Claude chat per page (`claude -p`,
  narrow tool allowlist — no rm/mv).
- `engine/reel.py` — real photos → 9:16 reel (ffmpeg zoompan moves + crossfades + title card + logo).
- `engine/username.py` — `taken` (certain) / `maybe-free` (confirm in the Instagram app).
- `engine/brands.json` — brand presets (language, look, rules, photo folders).
- `templates/PAGE-AGENT.md` — the page agent's rules, copied into each page as CLAUDE.md.

Rules: $0 only; nothing posts without approval; real photos for brand pages; never delete content folders.
