# Daily run (Claude scheduled task)

Each morning the Claude scheduled task makes **one** new reel and pushes it. Nothing is posted automatically:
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
Today's id = today's date in IST (YYYY-MM-DD). If `queue.json` already has that id, stop: today's reel is done.

## 3. Pick the topic
- Read `queue.json`. Every `topic` and `tag` in it is done already. **Never repeat one**, and avoid near-duplicates.
- Choose a practical Excel or MIS tip that fits the scene types and rules in **WRITE_SPECS.md**. Rotate categories so consecutive days differ (formula → shortcut → data cleaning → MIS report trick ...).
- **Every formula, shortcut and result must be correct.** Work out each result from the table data and double-check it.

## 4. Write the spec
Write `bank/000_today.json` exactly as **WRITE_SPECS.md** describes (no `id` or `tip_no`; those are added automatically).
Use `reels/2026-12-05/spec.json` and `reels/2026-12-06/spec.json` as examples.

## 5. Preview, then render
```bash
KOKORO_DIR=/home/claude/tts python3 generator/make_reel.py bank/000_today.json /tmp/prev --preview
```
Look at `/tmp/prev/preview.png`: no cut-off or overlapping text, and the table values and results are correct. Fix the spec if needed, then:
```bash
KOKORO_DIR=/home/claude/tts python3 scripts/next_reel.py
```
This renders the reel into `reels/<today>/`, adds it to `queue.json` and removes the spec from `bank/`.
(If `bank/` holds other specs, make sure `000_today.json` sorts first.)

## 6. Push
```bash
git add -A reels queue.json bank && git commit -m "Daily reel <today>: <tag>" && git push origin main
```
GitHub Pages publishes it within a few minutes, and Apps Script then emails the page to Satyam.
