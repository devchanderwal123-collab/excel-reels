"""Films stage.html frame by frame (stage.html must define END, ready() and seek(seconds)).
python3 film.py stills 0 2.5 16     -> s00.jpg, s01.jpg ... to look at before rendering
python3 film.py all reel.mp4        -> full 1080x1920 30 fps reel with the sound from audio.py"""
import http.server, os, re, subprocess, sys, threading, wave
from playwright.sync_api import sync_playwright

def build():
    s = open("app/Index.html", encoding="utf-8").read()
    # Google Fonts link -> the same families from npm @fontsource-variable (add them to package.json)
    fams = [x.replace("+", " ") for x in re.findall(r"family=([^:&\"]+)", s)]
    f = "".join('<link rel="stylesheet" href="node_modules/@fontsource-variable/%s/index.css">' % n.lower().replace(" ", "-") for n in fams)
    s = re.sub(r'<link href="https://fonts[^>]*>', f + "<style>::-webkit-scrollbar{display:none}</style>", s)
    for n in fams: s = s.replace("'%s'" % n, "'%s Variable'" % n)
    open("film_index.html", "w", encoding="utf-8").write(s)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

def page(p, errs):
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    pg = p.chromium.launch().new_page(viewport={"width": 1080, "height": 1920})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://127.0.0.1:%d/stage.html" % srv.server_port); pg.evaluate("ready()"); pg.wait_for_timeout(400)
    return pg

def stills(times):
    errs = []
    with sync_playwright() as p:
        pg = page(p, errs)
        for i, t in enumerate(times):
            pg.evaluate("t=>seek(t)", t); pg.screenshot(path="s%02d.jpg" % i, type="jpeg", quality=92)
    assert not errs, errs

def part(a, b, out):
    errs = []
    with sync_playwright() as p:
        pg = page(p, errs)
        f = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-r", "30", "-i", "-", "-c:v", "libx264",
                              "-crf", "17", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", "30", "tmp_" + out], stdin=subprocess.PIPE)
        for i in range(a, b):
            pg.evaluate("t=>seek(t)", i / 30); f.stdin.write(pg.screenshot(type="jpeg", quality=92))
        f.stdin.close()
        assert f.wait() == 0 and not errs, errs
    os.replace("tmp_" + out, out)

def everything(out):
    end = float(re.search(r"\bEND=([\d.]+)", open("stage.html", encoding="utf-8").read()).group(1))
    n = int(round(end * 30))
    subprocess.run([sys.executable, "audio.py"], check=True)
    w = wave.open("a.wav"); assert abs(w.getnframes() / w.getframerate() - end) < .05, "audio.py D must equal END in stage.html"
    ps = [subprocess.Popen([sys.executable, __file__, "part", str(a), str(b), o]) for a, b, o in ((0, n // 2, "v1.mp4"), (n // 2, n, "v2.mp4"))]
    assert [p.wait() for p in ps] == [0, 0], "render failed"
    open("l.txt", "w").write("file v1.mp4\nfile v2.mp4\n")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-i", "l.txt", "-i", "a.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-af", "loudnorm=I=-14:TP=-1.5", "-ar", "44100", "-ac", "2", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", out], check=True)
    print("done", out, end, "sec")

if __name__ == "__main__":
    build() if sys.argv[1] != "part" else None
    if sys.argv[1] == "stills": stills([float(x) for x in sys.argv[2:]])
    elif sys.argv[1] == "part": part(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
    else: everything(sys.argv[2])
