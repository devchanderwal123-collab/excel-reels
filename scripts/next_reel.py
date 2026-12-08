"""Take the next spec from bank/, render it as today's reel, add it to queue.json.
Run from the repo root:  python3 scripts/next_reel.py          (morning reel, id = YYYY-MM-DD)
                         REEL_SLOT=pm python3 scripts/next_reel.py  (5 PM reel, id = YYYY-MM-DD-pm)
Exit 0 with 'SKIP' if today's reel already exists. Exit 1 if the bank is empty
(GitHub then emails you that the workflow failed = time to add more specs)."""
import json, os, sys, glob, subprocess, datetime, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

today = os.environ.get("REEL_DATE") or (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")
if os.environ.get("REEL_SLOT", "am").lower() == "pm":
    today += "-pm"
queue = json.load(open("queue.json", encoding="utf-8"))
items = queue.get("items", [])

pending_specs = [json.load(open(p, encoding="utf-8")) for p in sorted(glob.glob("pending/*.json"))]
if any(it["id"] == today for it in items) or any(p.get("id") == today for p in pending_specs):
    print("SKIP: reel for %s already exists" % today); sys.exit(0)

bank = sorted(glob.glob("bank/*.json"))
if not bank:
    print("ERROR: topic bank is empty. Add new spec files to bank/ (see WRITE_SPECS.md).")
    sys.exit(1)

src = bank[0]
spec = json.load(open(src, encoding="utf-8"))
done_tags = set(it.get("tag", "").lower() for it in items)
if spec.get("tag", "").lower() in done_tags:
    print("WARNING: tag '%s' was already used before; making it anyway." % spec.get("tag"))

tip_no = max([int(it.get("tip_no", 0)) for it in items] + [int(p.get("tip_no", 0)) for p in pending_specs] + [0]) + 1
spec["id"] = today
spec["tip_no"] = tip_no

if os.environ.get("RENDER_ON_GITHUB") == "1":
    # Natural voice: GitHub Actions (render-reel.yml) renders pending/<id>.json after the push.
    os.makedirs("pending", exist_ok=True)
    with open(os.path.join("pending", today + ".json"), "w", encoding="utf-8") as f:
        json.dump(spec, f, ensure_ascii=False, indent=1)
    os.remove(src)
    print("OK: Tip #%d (%s) queued as pending/%s.json; GitHub Actions will render it after the push." % (tip_no, spec.get("tag"), today))
    sys.exit(0)

out_dir = os.path.join("reels", today)
os.makedirs(out_dir, exist_ok=True)
spec_path = os.path.join(out_dir, "spec.json")
json.dump(spec, open(spec_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

r = subprocess.run([sys.executable, "generator/make_reel.py", spec_path, out_dir])
if r.returncode != 0 or not os.path.exists(os.path.join(out_dir, "reel.mp4")):
    shutil.rmtree(out_dir, ignore_errors=True)
    print("ERROR: render failed for " + src); sys.exit(1)

subprocess.run([sys.executable, "scripts/make_page.py", out_dir], check=True)

items.append({"id": today, "tip_no": tip_no, "tag": spec.get("tag", ""), "topic": spec.get("topic", ""),
              "video": out_dir + "/reel.mp4", "cover": out_dir + "/cover.jpg", "page": out_dir + "/", "caption_file": out_dir + "/caption.txt"})
queue["items"] = items
json.dump(queue, open("queue.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
os.remove(src)

left = len(glob.glob("bank/*.json"))
print("OK: Tip #%d (%s) from %s. Specs left in bank: %d" % (tip_no, spec.get("tag"), os.path.basename(src), left))
if left <= 3:
    print("NOTE: bank is running low, add more specs soon.")
