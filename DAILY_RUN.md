# Daily run (Claude scheduled task)

Two Claude scheduled tasks each make **one** new reel and push it:
- **Morning (8:32 AM IST)**, slot `am`: id = `YYYY-MM-DD`. Category: a **formula** tip.
- **Evening (email by 5 PM)**, slot `pm`: id = `YYYY-MM-DD-pm`. Since 20 Dec 2026 this is an **Apps Script app reel**: follow **EVENING_RUN.md**, not this file.

Every reel also gets `cover.jpg` (the thumbnail). It is the video's first frame too. Nothing is posted automatically:
Apps Script emails Satyam a page with Download video, Copy caption and Mark as Posted.

## 1. Environment
```bash
pip install --break-system-packages -q kokoro-onnx soundfile numpy pillow
which ffmpeg
mkdir -p /home/claude/tts && cd /home/claude/tts
[ -f kokoro.onnx ] || curl -sSL -o kokoro.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
[ -f voices-v1.0.bin ] || curl -sSL -o voices-v1.0.bin https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
```

## 2. Check today
Today's id = today's date in IST (YYYY-MM-DD), plus `-pm` for the evening slot. If `queue.json` already has that id, stop: this slot's reel is done.

## 3. Pick the topic
- Read `queue.json`. Every `topic` and `tag` in it is done already. **Never repeat one**, and avoid near-duplicates.
- Choose a practical Excel or MIS tip that fits the scene types and rules in **WRITE_SPECS.md**. Morning = formula; evening = shortcut / data cleaning / MIS report trick (rotate these). Don't pick the same function or shortcut as the reel just before it.
- Optional `"cover": ["line 1", "line 2", "line 3"]` sets the thumbnail text; without it the hook lines are used.
- **Every formula, shortcut and result must be correct.** Work out each result from the table data and double-check it.

## 4. Write the spec
Write `bank/000_today.json` exactly as **WRITE_SPECS.md** describes (no `id` or `tip_no`; those are added automatically).
Use `reels/2026-12-05/spec.json` and `reels/2026-12-06/spec.json` as examples.

## 5. Preview, then render
```bash
KOKORO_DIR=/home/claude/tts python3 generator/make_reel.py bank/000_today.json /tmp/prev --preview
```
Look at `/tmp/prev/preview.png` (first panel = the cover/thumbnail): no cut-off or overlapping text, and the table values and results are correct.
(The preview uses the offline voice only for timing; the real reel uses the Sarvam voice.) Fix the spec if needed, then:
```bash
RENDER_ON_GITHUB=1 python3 scripts/next_reel.py                # morning
RENDER_ON_GITHUB=1 REEL_SLOT=pm python3 scripts/next_reel.py   # evening
```
This moves the spec to `pending/<id>.json` (with id and tip number). After the push, GitHub Actions (`render-reel.yml`)
renders it with the natural Sarvam voice into `reels/<id>/` (`reel.mp4`, `cover.jpg`, `caption.txt`, page `index.html`),
adds it to `queue.json` and deletes the pending file. Without `RENDER_ON_GITHUB=1` it renders here with the offline voice (backup).
(If `bank/` holds other specs, make sure `000_today.json` sorts first.)

## 6. Push
```bash
git add -A pending reels queue.json bank && git commit -m "Daily reel <today>: <tag>" && git push origin main
```
Then check that the "Render Reel" run for this push succeeds (`gh api "repos/devchanderwal123-collab/excel-reels/actions/runs?per_page=3"`),
waiting up to ~10 minutes. GitHub Pages publishes it, and Apps Script then emails the approve page to Satyam.
