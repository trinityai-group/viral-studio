#!/usr/bin/env python3
"""Trinity Viral Studio — local studio for building Instagram pages, one folder per page.

  python3 server.py [--port 8790] [--pages ~/projects/viral-pages] [--no-open]

Standard library only. Binds to 127.0.0.1. Each page folder gets page.json, brand.json, CLAUDE.md
(the page agent's rules), photos/ and reels/. The chat runs Claude Code headlessly inside the page
folder with a narrow tool allowlist (no rm/mv: content folders are never deleted).
"""
import argparse, html, json, mimetypes, os, pathlib, re, shutil, subprocess, sys, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, unquote, parse_qs

STUDIO = pathlib.Path(__file__).resolve().parent
ENGINE = STUDIO / "engine"
UI = STUDIO / "ui"
BRANDS = json.loads((ENGINE / "brands.json").read_text())
SOCIAL_PY = pathlib.Path.home() / "projects/trinity-dash/tools/.venv-social/bin/python"
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{1,40}$")
PHOTO_EXT = {".jpg", ".jpeg", ".png", ".webp", ".heic"}
MAX_UPLOAD = 40 * 1024 * 1024
STEPS = ["concept", "packaging", "reels", "post", "learn"]
CHAT_TOOLS = ",".join([
    "Read", "Write", "Edit", "Glob", "Grep", "WebSearch", "WebFetch",
    "Bash(python3:*)", "Bash(ffmpeg:*)", "Bash(ffprobe:*)", "Bash(ls:*)", "Bash(cp:*)",
    "Bash(mkdir:*)", "Bash(sips:*)", "Bash(magick:*)",
])
PAGES = pathlib.Path.home() / "projects/viral-pages"
LOCK = threading.Lock()


# ---------- page helpers ----------

def page_dir(slug: str) -> pathlib.Path:
    if not SLUG.match(slug or ""):
        raise ValueError("bad page name")
    return PAGES / slug


def read_page(slug: str) -> dict:
    d = page_dir(slug)
    pj = d / "page.json"
    if not pj.is_file():
        raise FileNotFoundError(slug)
    data = json.loads(pj.read_text())
    data["concept"] = (d / "concept.md").read_text() if (d / "concept.md").exists() else ""
    data["photos"] = sorted(p.name for p in (d / "photos").iterdir()
                            if p.suffix.lower() in PHOTO_EXT) if (d / "photos").is_dir() else []
    reels = []
    if (d / "reels").is_dir():
        for r in sorted((d / "reels").iterdir()):
            if r.is_dir() and (r / "reel.mp4").exists():
                cap = (r / "caption.txt").read_text() if (r / "caption.txt").exists() else ""
                reels.append({"id": r.name, "caption": cap,
                              "post": json.loads((r / "post.json").read_text()) if (r / "post.json").exists() else None})
    data["reels"] = reels
    # Trinity Motion clips (one photo + a camera preset), newest last
    data["motion"] = sorted(p.name for p in (d / "motion").glob("*.mp4")) if (d / "motion").is_dir() else []
    data["has_avatar"] = (d / "avatar.jpg").exists()
    hj = d / "handles.json"
    data["handles"] = json.loads(hj.read_text()) if hj.exists() else []
    return data


def write_page(slug: str, patch: dict):
    d = page_dir(slug)
    with LOCK:
        cur = json.loads((d / "page.json").read_text())
        for k in ("name", "handle", "bio", "category", "step"):
            if k in patch:
                v = str(patch[k])[:400]
                if k == "handle":
                    v = v.strip().lstrip("@").lower()
                if k == "step" and v not in STEPS:
                    continue
                cur[k] = v
        (d / "page.json").write_text(json.dumps(cur, indent=2, ensure_ascii=False))


def create_page(slug: str, brand: str, idea: str) -> dict:
    d = page_dir(slug)
    if d.exists():
        raise FileExistsError(slug)
    if brand not in BRANDS:
        raise ValueError("unknown brand")
    (d / "photos").mkdir(parents=True)
    (d / "reels").mkdir()
    (d / ".studio").mkdir()
    page = {"slug": slug, "brand": brand, "name": BRANDS[brand]["name"], "handle": "", "bio": "",
            "category": "", "step": "concept", "idea": idea[:1000]}
    (d / "page.json").write_text(json.dumps(page, indent=2, ensure_ascii=False))
    (d / "brand.json").write_text(json.dumps(BRANDS[brand], indent=2, ensure_ascii=False))
    agent = (STUDIO / "templates/PAGE-AGENT.md").read_text().replace("<studio>", str(STUDIO))
    agent = agent.replace("../../trinity-viral-studio", str(STUDIO))
    (d / "CLAUDE.md").write_text(agent)
    (d / ".gitignore").write_text(".studio/\n*.mp4\n")
    return page


def safe_file(slug: str, rel: str) -> pathlib.Path:
    d = page_dir(slug).resolve()
    f = (d / rel).resolve()
    if d not in f.parents or not f.is_file() or ".studio" in f.parts:
        raise FileNotFoundError(rel)
    return f


# ---------- profile preview (our own mock, server-rendered) ----------

def preview_html(slug: str) -> str:
    p = read_page(slug)
    e = html.escape
    avatar = f"/files/{slug}/avatar.jpg" if p["has_avatar"] else ""
    tiles = "".join(
        f'<a class="t" href="/files/{slug}/reels/{r["id"]}/reel.mp4" target="_blank">'
        f'<img src="/files/{slug}/reels/{r["id"]}/cover.jpg" alt="Reel {e(r["id"])}"><span>▶</span></a>'
        for r in reversed(p["reels"])) or '<p class="empty">No reels yet.</p>'
    bio = "<br>".join(e(l) for l in p.get("bio", "").splitlines())
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>@{e(p.get('handle') or slug)} preview</title>
<style>
body{{margin:0;background:#000;color:#f5f5f5;font:15px -apple-system,system-ui,sans-serif}}
.w{{max-width:480px;margin:0 auto;padding:16px}}
.top{{display:flex;gap:20px;align-items:center}}
.av{{width:88px;height:88px;border-radius:50%;background:#222 center/cover;border:2px solid #333;flex:none}}
.h{{font-weight:700;font-size:20px}} .stats{{display:flex;gap:18px;margin-top:6px;color:#ccc}}
.stats b{{color:#fff}} .name{{font-weight:600;margin-top:14px}} .cat{{color:#a8a8a8}}
.bio{{margin-top:4px;line-height:1.4}} .btn{{display:flex;gap:8px;margin:14px 0}}
.btn span{{flex:1;text-align:center;background:#262626;border-radius:8px;padding:8px;font-weight:600}}
.g{{display:grid;grid-template-columns:repeat(3,1fr);gap:2px;margin-top:8px}}
.t{{position:relative;aspect-ratio:9/16;background:#111;display:block}}
.t img{{width:100%;height:100%;object-fit:cover}} .t span{{position:absolute;top:6px;right:8px}}
.empty{{grid-column:1/-1;color:#888;text-align:center;padding:40px 0}}
.note{{color:#777;font-size:12px;text-align:center;margin-top:16px}}
</style></head><body><div class="w">
<div class="top"><div class="av" style="background-image:url('{avatar}')"></div>
<div><div class="h">{e(p.get('handle') or 'your_handle')}</div>
<div class="stats"><span><b>{len(p['reels'])}</b> posts</span><span><b>—</b> followers</span><span><b>—</b> following</span></div></div></div>
<div class="name">{e(p.get('name',''))}</div><div class="cat">{e(p.get('category',''))}</div>
<div class="bio">{bio}</div>
<div class="btn"><span>Follow</span><span>Message</span></div>
<div class="g">{tiles}</div>
<p class="note">Preview only. Follower numbers are left blank on purpose.</p>
</div></body></html>"""


# ---------- HTTP ----------

class H(BaseHTTPRequestHandler):
    server_version = "TrinityViralStudio/1"

    def log_message(self, fmt, *args):
        sys.stderr.write("· " + fmt % args + "\n")

    def send(self, code, body, ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False)
        if isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_UPLOAD:
            raise ValueError("too large")
        return self.rfile.read(n) if n else b""

    def json_body(self):
        try:
            return json.loads(self.body() or b"{}")
        except json.JSONDecodeError:
            raise ValueError("bad json")

    def same_origin(self):
        # Block other websites from driving the studio (CSRF from a browser tab).
        o = self.headers.get("Origin")
        return o is None or o == f"http://127.0.0.1:{self.server.server_port}" or o == f"http://localhost:{self.server.server_port}"

    def stream_start(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

    def w(self, text):
        try:
            self.wfile.write(text.encode())
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass

    # --- GET ---
    def do_GET(self):
        u = urlparse(self.path)
        path = unquote(u.path)
        try:
            if path == "/":
                return self.send(200, (UI / "index.html").read_bytes(), "text/html; charset=utf-8")
            if path.startswith("/ui/"):
                f = (UI / path[4:]).resolve()
                if UI.resolve() not in f.parents or not f.is_file():
                    return self.send(404, {"error": "not found"})
                return self.send(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] or "application/octet-stream")
            if path == "/api/brands":
                return self.send(200, {k: {"name": v["name"], "language": v["language"]} for k, v in BRANDS.items()})
            if path == "/api/pages":
                out = []
                if PAGES.is_dir():
                    for d in sorted(PAGES.iterdir()):
                        if (d / "page.json").is_file():
                            pj = json.loads((d / "page.json").read_text())
                            out.append({k: pj.get(k) for k in ("slug", "brand", "name", "handle", "step")})
                return self.send(200, out)
            m = re.match(r"^/api/page/([^/]+)$", path)
            if m:
                return self.send(200, read_page(m.group(1)))
            m = re.match(r"^/files/([^/]+)/(.+)$", path)
            if m:
                f = safe_file(m.group(1), m.group(2))
                return self.send(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] or "application/octet-stream")
            m = re.match(r"^/preview/([^/]+)$", path)
            if m:
                return self.send(200, preview_html(m.group(1)), "text/html; charset=utf-8")
            return self.send(404, {"error": "not found"})
        except FileNotFoundError:
            return self.send(404, {"error": "not found"})
        except ValueError as e:
            return self.send(400, {"error": str(e)})

    # --- POST ---
    def do_POST(self):
        if not self.same_origin():
            return self.send(403, {"error": "forbidden origin"})
        u = urlparse(self.path)
        path = unquote(u.path)
        try:
            if path == "/api/pages":
                b = self.json_body()
                return self.send(200, create_page(b.get("slug", ""), b.get("brand", "custom"), b.get("idea", "")))
            m = re.match(r"^/api/page/([^/]+)/(save|upload|handles|reel|chat|avatar|caption|motion)$", path)
            if not m:
                return self.send(404, {"error": "not found"})
            slug, action = m.groups()
            d = page_dir(slug)
            if not (d / "page.json").is_file():
                return self.send(404, {"error": "no such page"})
            if action == "save":
                write_page(slug, self.json_body())
                return self.send(200, read_page(slug))
            if action in ("upload", "avatar"):
                name = pathlib.Path(parse_qs(u.query).get("name", ["photo.jpg"])[0]).name
                ext = pathlib.Path(name).suffix.lower()
                if ext not in PHOTO_EXT:
                    return self.send(400, {"error": "photos only (jpg, png, webp, heic)"})
                data = self.body()
                if action == "avatar":
                    tmp = d / ".studio" / ("avatar-src" + ext)
                    tmp.write_bytes(data)
                    subprocess.run(["sips", "-s", "format", "jpeg", "-Z", "640", str(tmp), "--out", str(d / "avatar.jpg")],
                                   capture_output=True)
                    return self.send(200, {"ok": True})
                safe = re.sub(r"[^a-z0-9._-]", "-", name.lower())
                (d / "photos" / safe).write_bytes(data)
                return self.send(200, {"ok": True, "name": safe})
            if action == "handles":
                handles = [h for h in re.split(r"[,\s]+", self.json_body().get("handles", "")) if h][:30]
                handles = [h.lstrip("@").lower() for h in handles if re.match(r"^@?[A-Za-z0-9._]{1,30}$", h)]
                if not handles:
                    return self.send(400, {"error": "no valid handles"})
                return self.run_handles(d, handles)
            if action == "reel":
                b = self.json_body()
                photos = [pathlib.Path(p).name for p in b.get("photos", [])][:12]
                if not photos:
                    return self.send(400, {"error": "pick photos first"})
                cmd = [sys.executable, str(ENGINE / "reel.py"), "--page", str(d), "--photos", ",".join(photos),
                       "--seconds", str(max(2.0, min(8.0, float(b.get("seconds", 4)))))]
                if b.get("title"):
                    cmd += ["--title", str(b["title"])[:120]]
                if (d / "logo.png").exists() and b.get("logo"):
                    cmd += ["--logo", str(d / "logo.png")]
                p = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
                if p.returncode != 0:
                    return self.send(500, {"error": (p.stderr or p.stdout)[-600:]})
                return self.send(200, json.loads(p.stdout.strip().splitlines()[-1]))
            if action == "motion":
                b = self.json_body()
                photo = pathlib.Path(str(b.get("photo", ""))).name
                if not photo or not (d / "photos" / photo).is_file():
                    return self.send(400, {"error": "pick one photo first"})
                preset = str(b.get("preset", "dolly_in"))
                aspect = str(b.get("aspect", "9:16"))
                cmd = [sys.executable, str(ENGINE / "motion.py"), "--photo", str(d / "photos" / photo),
                       "--preset", preset, "--aspect", aspect, "--out", str(d / "motion"),
                       "--seconds", str(max(2.0, min(10.0, float(b.get("seconds", 4)))))]
                if (d / "logo.png").exists() and b.get("logo"):
                    cmd += ["--logo", str(d / "logo.png")]
                p = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
                if p.returncode != 0:
                    return self.send(500, {"error": (p.stderr or p.stdout)[-600:]})
                res = json.loads(p.stdout.strip().splitlines()[-1])
                res["name"] = pathlib.Path(res["video"]).name
                return self.send(200, res)
            if action == "caption":
                b = self.json_body()
                rid = str(b.get("id", ""))
                if not re.match(r"^[0-9]{2,3}$", rid) or not (d / "reels" / rid).is_dir():
                    return self.send(400, {"error": "unknown reel"})
                (d / "reels" / rid / "caption.txt").write_text(str(b.get("text", ""))[:2200])
                return self.send(200, {"ok": True})
            if action == "chat":
                return self.run_chat(d, str(self.json_body().get("message", ""))[:6000])
        except FileExistsError:
            return self.send(409, {"error": "a page with that name already exists"})
        except (ValueError, TypeError) as e:
            return self.send(400, {"error": str(e)})
        except subprocess.TimeoutExpired:
            return self.send(504, {"error": "took too long"})

    def run_handles(self, d, handles):
        py = str(SOCIAL_PY) if SOCIAL_PY.exists() else sys.executable
        self.stream_start()
        p = subprocess.Popen([py, str(ENGINE / "username.py"), ",".join(handles), "--out", str(d / "handles.json")],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in p.stdout:
            self.w(line)
        p.wait()

    def run_chat(self, d, message):
        if not message.strip():
            return self.send(400, {"error": "empty message"})
        if not shutil.which("claude"):
            return self.send(500, {"error": "claude CLI not found"})
        sess_file = d / ".studio" / "session"
        cmd = ["claude", "-p", message, "--output-format", "stream-json", "--verbose",
               "--include-partial-messages", "--permission-mode", "dontAsk",
               "--allowedTools", CHAT_TOOLS, "--add-dir", str(STUDIO)]
        if sess_file.exists():
            cmd += ["--resume", sess_file.read_text().strip()]
        self.stream_start()
        p = subprocess.Popen(cmd, cwd=d, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for line in p.stdout:
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            t = ev.get("type")
            if t == "stream_event":
                e = ev.get("event", {})
                if e.get("type") == "content_block_delta" and e.get("delta", {}).get("type") == "text_delta":
                    self.w(e["delta"]["text"])
                elif e.get("type") == "content_block_start" and e.get("content_block", {}).get("type") == "tool_use":
                    self.w(f"\n[{e['content_block'].get('name')}]\n")
            elif t == "result":
                if ev.get("session_id"):
                    sess_file.write_text(ev["session_id"])
                if ev.get("is_error"):
                    self.w("\n(error: " + str(ev.get("result", ""))[:300] + ")")
        p.wait()
        if p.returncode not in (0, None):
            err = (p.stderr.read() or "")[-300:]
            if err:
                self.w("\n(" + err + ")")


def main():
    global PAGES
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8790)
    ap.add_argument("--pages", default=str(PAGES))
    ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args()
    PAGES = pathlib.Path(a.pages).expanduser()
    PAGES.mkdir(parents=True, exist_ok=True)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), H)
    url = f"http://127.0.0.1:{a.port}"
    print(f"Trinity Viral Studio on {url}  (pages: {PAGES})  Ctrl+C to stop", flush=True)
    if not a.no_open:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
