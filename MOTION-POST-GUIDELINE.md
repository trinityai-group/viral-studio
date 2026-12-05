# Motion post guideline (for every Trinity brand)

Read by Claude in VS Code / the terminal / the Studio before making posts with Trinity Motion
(skill `trinity-motion`). One clip = one real photo + one camera move. A post = 3–5 clips joined.

## 1. Pick the photos
- Real photos only: our work, our products, our people. Never AI-generated people.
- Clean originals: no screenshots with Instagram text burned in, no watermarks.
- Best 3D: something close to the camera (a person, a bowl, a tool, a roof edge) + a background.

## 2. Pick the move (match the moment)
| Moment in the post | Move |
|---|---|
| Hook (first 1–2 s) | `crash_zoom` or `dolly_zoom` |
| Show the product / the work | `dolly_in` or `orbit_right` |
| Reveal the place / the size | `dolly_out` or `crane_up` |
| Aerial-style roof / property | `drone_push` |
| Calm detail / texture | `parallax_sway` |
| Ending, before the logo card | `dolly_out` |
Vary moves: never the same move twice in a row.

## 3. Shape and length
- Reels / TikTok / Shorts: `9:16`. Feed: `4:5`. YouTube: `16:9`.
- 3–4 s per clip, 12–20 s per post.

## 4. Brand on every clip
| Brand | Logo | Text style | Must have |
|---|---|---|---|
| Earth Berry | `eb_cream.png` | futuristic font, short lines | logo on every video, real people, current IG music added in the app |
| Membrane Roofing | MRS gold badge | Playfair, cream + gold #C7A86B, Inter kicker | no invented numbers; "free inspection" CTA |
| D'Almeida Properties | crest | Playfair, gold price | AMI 27933 on the end card |
| D'Almeida Construção | crest | neon green on dark | real job photos only |
| Trinity AI | Trinity mark | clean sans | — |

## 5. Before posting
- Every clip is a draft. Show Rafael. Post only after a yes (D'Almeida Construção is the only autonomous brand).
- No invented figures, reviews or results on screen.
- Files to Rafael's phone must be under 30 MB (re-encode with `-crf 26`).

## How to run
- Studio: http://localhost:8790 → page → 3 · photos → tap ONE photo → 4 · Motion → move → Make the clip.
- Many clips at once (CLI):
  `for m in crash_zoom dolly_in orbit_right dolly_out; do python3 engine/motion.py --photo P.jpg --preset $m --logo logo.png --out out/; done`
