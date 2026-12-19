"""Publish a finished Apps Script reel as today's evening reel (reels/<date>-pm/ + queue.json).
python3 scripts/add_evening.py <studio_work_dir> "<tag>" "<topic>" [cover_second]
The work dir needs reel.mp4, caption.txt, app/Code.gs and app/Index.html."""
import datetime, json, os, shutil, subprocess, sys

work, tag, topic = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]
cover = sys.argv[4] if len(sys.argv) > 4 else "2"
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
rid = os.environ.get("REEL_DATE") or (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")
rid += "-pm"
queue = json.load(open("queue.json", encoding="utf-8")); items = queue["items"]
if any(i["id"] == rid for i in items): sys.exit("SKIP: %s already exists" % rid)
if tag.lower() in [i["tag"].lower() for i in items]: sys.exit("ERROR: tag already used: " + tag)
info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration", "-of", "json", work + "/reel.mp4"],
                                 check=True, capture_output=True).stdout)
kinds = {s["codec_type"]: s for s in info["streams"]}
if "audio" not in kinds or (kinds["video"]["width"], kinds["video"]["height"]) != (1080, 1920) or not 15 <= float(info["format"]["duration"]) <= 32:
    sys.exit("ERROR: reel must be 1080x1920 with sound, 15-32 sec")
cap = open(work + "/caption.txt", encoding="utf-8").read().strip()
if not 50 < len(cap) < 2200: sys.exit("ERROR: caption length")
d = "reels/" + rid
os.makedirs(d + "/code")
shutil.copy(work + "/reel.mp4", d); shutil.copy(work + "/caption.txt", d)
for f in ("Code.gs", "Index.html"): shutil.copy(work + "/app/" + f, d + "/code/" + f + ".txt")  # .txt so the browser shows the code
subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", cover, "-i", d + "/reel.mp4", "-frames:v", "1", "-q:v", "2", d + "/cover.jpg"], check=True)
tip = max(int(i["tip_no"]) for i in items) + 1
json.dump({"id": rid, "tip_no": tip, "tag": tag, "topic": topic, "caption": cap}, open(d + "/spec.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
subprocess.run([sys.executable, "scripts/make_page.py", d], check=True)
items.append({"id": rid, "tip_no": tip, "tag": tag, "topic": topic, "video": d + "/reel.mp4", "cover": d + "/cover.jpg", "page": d + "/", "caption_file": d + "/caption.txt"})
json.dump(queue, open("queue.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("OK: %s (Tip #%d) %s" % (rid, tip, topic))
