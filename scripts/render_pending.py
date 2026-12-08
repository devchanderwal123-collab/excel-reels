"""Render every spec in pending/ (written by next_reel.py with RENDER_ON_GITHUB=1) into reels/<id>/,
add it to queue.json and delete the pending file. Runs in GitHub Actions with TTS_ENGINE=edge
(natural Microsoft voice); falls back to Kokoro inside make_reel.py if that voice is unavailable."""
import glob, json, os, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
failed = 0
for src in sorted(glob.glob("pending/*.json")):
    spec = json.load(open(src, encoding="utf-8"))
    rid = spec["id"]
    out_dir = os.path.join("reels", rid)
    os.makedirs(out_dir, exist_ok=True)
    spec_path = os.path.join(out_dir, "spec.json")
    with open(spec_path, "w", encoding="utf-8") as f:
        json.dump(spec, f, ensure_ascii=False, indent=1)
    r = subprocess.run([sys.executable, "generator/make_reel.py", spec_path, out_dir])
    if r.returncode != 0 or not os.path.exists(os.path.join(out_dir, "reel.mp4")):
        shutil.rmtree(out_dir, ignore_errors=True)
        print("ERROR: render failed for " + src); failed += 1; continue
    subprocess.run([sys.executable, "scripts/make_page.py", out_dir], check=True)
    with open("queue.json", encoding="utf-8") as f:
        queue = json.load(f)
    items = queue.setdefault("items", [])
    if not any(it["id"] == rid for it in items):
        items.append({"id": rid, "tip_no": spec.get("tip_no"), "tag": spec.get("tag", ""), "topic": spec.get("topic", ""),
                      "video": out_dir + "/reel.mp4", "cover": out_dir + "/cover.jpg", "page": out_dir + "/",
                      "caption_file": out_dir + "/caption.txt"})
        with open("queue.json", "w", encoding="utf-8") as f:
            json.dump(queue, f, ensure_ascii=False, indent=1)
    os.remove(src)
    print("OK: rendered %s (Tip #%s)" % (rid, spec.get("tip_no")))
sys.exit(1 if failed else 0)
