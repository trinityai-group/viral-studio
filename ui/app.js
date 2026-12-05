const $ = (s) => document.querySelector(s);
const STEPS = ["concept", "packaging", "reels", "post", "learn"];
let current = null;      // page slug
let picked = [];         // selected photo names, in order

function toast(msg) {
  const t = $("#toast"); t.textContent = msg; t.classList.add("show");
  clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.remove("show"), 2600);
}
async function api(path, opts = {}) {
  const r = await fetch(path, opts);
  const isJson = (r.headers.get("content-type") || "").includes("json");
  const data = isJson ? await r.json() : await r.text();
  if (!r.ok) throw new Error((data && data.error) || r.statusText);
  return data;
}
const post = (path, body) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
async function stream(path, body, onText) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) { let e = r.statusText; try { e = (await r.json()).error; } catch {} throw new Error(e); }
  const reader = r.body.getReader(); const dec = new TextDecoder();
  for (;;) { const { done, value } = await reader.read(); if (done) break; onText(dec.decode(value, { stream: true })); }
}

async function loadBrands() {
  const b = await api("/api/brands");
  $("#npBrand").innerHTML = Object.entries(b).map(([k, v]) => `<option value="${k}">${v.name}</option>`).join("");
}
async function loadPages() {
  const pages = await api("/api/pages");
  $("#pageList").innerHTML = pages.length ? "" : '<li class="muted small">No pages yet.</li>';
  for (const p of pages) {
    const li = document.createElement("li"); const b = document.createElement("button");
    b.type = "button"; b.setAttribute("aria-current", String(p.slug === current));
    b.innerHTML = `${esc(p.slug)}<span class="sub">${esc(p.name || "")} · ${esc(p.step)}</span>`;
    b.onclick = () => openPage(p.slug); li.appendChild(b); $("#pageList").appendChild(li);
  }
}
function esc(s) { return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }

async function openPage(slug) {
  const switched = slug !== current;
  current = slug; if (switched) picked = [];
  const p = await api(`/api/page/${slug}`);
  $("#emptyState").hidden = true; $("#pageView").hidden = false;
  $("#pvTitle").textContent = p.handle ? "@" + p.handle : slug;
  $("#pvBrand").textContent = `${p.name} · ${p.brand}`;
  $("#pvPreview").href = `/preview/${slug}`;
  const at = STEPS.indexOf(p.step);
  $("#steps").innerHTML = STEPS.map((s, i) => `<li class="${i === at ? "on" : i < at ? "done" : ""}">${i + 1} ${s}</li>`).join("");
  $("#pvConcept").textContent = p.concept;
  $("#pkHandle").value = p.handle || ""; $("#pkName").value = p.name || "";
  $("#pkCat").value = p.category || ""; $("#pkBio").value = p.bio || "";
  $("#hcOut").textContent = (p.handles || []).map((h) => `${h.verdict.padEnd(11)} @${h.handle}`).join("\n");
  renderPhotos(p.photos); renderReels(p.reels); renderMotion(p.motion || []);
  $("#chatIn").disabled = false; $("#chatBtn").disabled = false;
  if (switched) $("#chatLog").innerHTML = "";
  loadPages();
}

function renderPhotos(photos) {
  const g = $("#photoGrid"); g.innerHTML = photos.length ? "" : '<p class="muted small">No photos yet. Add real photos of the work.</p>';
  for (const name of photos) {
    const b = document.createElement("button"); b.type = "button"; b.className = "ph";
    b.setAttribute("aria-pressed", String(picked.includes(name))); b.setAttribute("aria-label", `Photo ${name}`);
    b.innerHTML = `<img src="/files/${current}/photos/${encodeURIComponent(name)}" alt="" loading="lazy">`;
    const i = picked.indexOf(name); if (i >= 0) b.insertAdjacentHTML("beforeend", `<span class="n">${i + 1}</span>`);
    b.onclick = () => {
      const k = picked.indexOf(name);
      if (k >= 0) picked.splice(k, 1); else if (picked.length < 12) picked.push(name); else return toast("Up to 12 photos");
      renderPhotos(photos);
    };
    g.appendChild(b);
  }
}
function renderReels(reels) {
  const box = $("#reels"); box.innerHTML = "";
  for (const r of [...reels].reverse()) {
    const d = document.createElement("div"); d.className = "reel";
    d.innerHTML = `<strong>Reel ${esc(r.id)}</strong>
      <video controls preload="metadata" playsinline poster="/files/${current}/reels/${r.id}/cover.jpg" src="/files/${current}/reels/${r.id}/reel.mp4"></video>
      <label>Caption<textarea rows="4">${esc(r.caption)}</textarea></label>
      <div class="row"><a class="btn" download href="/files/${current}/reels/${r.id}/reel.mp4">Download</a>
      <button class="btn" type="button">Save caption</button></div>`;
    d.querySelector("button").onclick = async () => {
      try { await post(`/api/page/${current}/caption`, { id: r.id, text: d.querySelector("textarea").value }); toast("Caption saved"); }
      catch (e) { toast(e.message); }
    };
    box.appendChild(d);
  }
}

async function upload(kind, files) {
  for (const f of files) {
    await api(`/api/page/${current}/${kind}?name=${encodeURIComponent(f.name)}`, { method: "POST", body: f });
  }
}

function addMsg(cls, text) {
  const m = document.createElement("div"); m.className = "msg " + cls; m.textContent = text;
  $("#chatLog").appendChild(m); m.scrollIntoView({ block: "end" }); return m;
}
async function ask(text) {
  if (!current) return toast("Open a page first");
  addMsg("me", text); const m = addMsg("ai", "…"); let got = "";
  $("#chatBtn").disabled = true;
  try {
    await stream(`/api/page/${current}/chat`, { message: text }, (t) => { got += t; m.textContent = got; m.scrollIntoView({ block: "end" }); });
    if (!got.trim()) m.textContent = "(no answer)";
  } catch (e) { m.textContent = "Couldn't reach the assistant: " + e.message; }
  $("#chatBtn").disabled = false;
  openPage(current);
}

// ---- events ----
$("#newPage").onsubmit = async (e) => {
  e.preventDefault();
  try {
    const p = await post("/api/pages", { slug: $("#npSlug").value.trim(), brand: $("#npBrand").value, idea: $("#npIdea").value });
    $("#newPage").reset(); toast("Page created"); openPage(p.slug);
  } catch (err) { toast(err.message); }
};
$("#pkg").onsubmit = async (e) => {
  e.preventDefault();
  try {
    await post(`/api/page/${current}/save`, { handle: $("#pkHandle").value, name: $("#pkName").value, category: $("#pkCat").value, bio: $("#pkBio").value });
    toast("Packaging saved"); openPage(current);
  } catch (err) { toast(err.message); }
};
$("#hcRun").onclick = async () => {
  const out = $("#hcOut"); out.textContent = "Checking (about 2 seconds per handle)…\n";
  try { await stream(`/api/page/${current}/handles`, { handles: $("#hcList").value }, (t) => { out.textContent += t; }); }
  catch (e) { out.textContent += e.message; }
};
$("#photoIn").onchange = async (e) => {
  try { await upload("upload", e.target.files); toast("Photos added"); openPage(current); } catch (err) { toast(err.message); }
  e.target.value = "";
};
$("#avatarIn").onchange = async (e) => {
  try { await upload("avatar", e.target.files); toast("Profile picture saved"); } catch (err) { toast(err.message); }
  e.target.value = "";
};
$("#reelForm").onsubmit = async (e) => {
  e.preventDefault();
  if (!picked.length) return toast("Tap photos to pick them first");
  $("#rBtn").disabled = true; $("#reelMsg").textContent = "Building reel…";
  try {
    const r = await post(`/api/page/${current}/reel`, { photos: picked, title: $("#rTitle").value, seconds: $("#rSecs").value });
    $("#reelMsg").textContent = `Reel ready (${r.seconds}s).`; picked = []; openPage(current);
  } catch (err) { $("#reelMsg").textContent = "Couldn't build the reel: " + err.message; }
  $("#rBtn").disabled = false;
};
// ---------- Trinity Motion (Higgsfield-style camera moves on one real photo) ----------
const MOVES = [
  ["dolly_in", "Dolly in", "Slow push towards the subject"],
  ["dolly_out", "Dolly out", "Pull back to reveal"],
  ["crash_zoom", "Crash zoom", "Calm, then a hard punch-in"],
  ["dolly_zoom", "Dolly zoom", "Vertigo: background stretches"],
  ["orbit_left", "Orbit left", "Arc around the subject"],
  ["orbit_right", "Orbit right", "Arc the other way"],
  ["crane_up", "Crane up", "Rise up over the scene"],
  ["crane_down", "Crane down", "Lower down into the scene"],
  ["drone_push", "Drone push", "Fly in and tilt down"],
  ["parallax_sway", "Parallax sway", "Gentle 3D side-to-side"],
];
let move = "dolly_in";
function renderMoves() {
  const g = $("#moveGrid"); g.innerHTML = "";
  for (const [id, name, hint] of MOVES) {
    const b = document.createElement("button"); b.type = "button"; b.className = "move"; b.setAttribute("role", "radio");
    b.setAttribute("aria-checked", String(id === move)); b.innerHTML = `<strong>${name}</strong><span>${hint}</span>`;
    b.onclick = () => { move = id; renderMoves(); };
    g.appendChild(b);
  }
}
function renderMotion(list) {
  const box = $("#motion"); box.innerHTML = "";
  for (const n of [...list].reverse()) {
    const d = document.createElement("div"); d.className = "reel";
    const src = `/files/${current}/motion/${encodeURIComponent(n)}`;
    d.innerHTML = `<strong>${esc(n.replace(/\.mp4$/, ""))}</strong>
      <video controls preload="metadata" playsinline loop src="${src}"></video>
      <div class="row"><a class="btn" download href="${src}">Download</a></div>`;
    box.appendChild(d);
  }
}
renderMoves();
$("#motionForm").onsubmit = async (e) => {
  e.preventDefault();
  if (picked.length !== 1) return toast("Tap exactly one photo for a camera move");
  $("#mBtn").disabled = true; $("#motionMsg").textContent = "Making the clip… about 1–2 minutes (the first one loads the 3D model).";
  try {
    const r = await post(`/api/page/${current}/motion`, { photo: picked[0], preset: move, aspect: $("#mAspect").value, seconds: $("#mSecs").value, logo: $("#mLogo").checked });
    $("#motionMsg").textContent = `Clip ready: ${r.name}`; openPage(current);
  } catch (err) { $("#motionMsg").textContent = "Couldn't make the clip: " + err.message; }
  $("#mBtn").disabled = false;
};
$("#chatForm").onsubmit = (e) => { e.preventDefault(); const t = $("#chatIn").value.trim(); if (t) { $("#chatIn").value = ""; ask(t); } };
$("#chatIn").onkeydown = (e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) $("#chatForm").requestSubmit(); };
document.addEventListener("click", (e) => { const b = e.target.closest("[data-ask]"); if (b) ask(b.dataset.ask); });

loadBrands(); loadPages();
