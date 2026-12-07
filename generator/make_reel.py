"""Excel/MIS reel generator.
Usage:  python3 make_reel.py <spec.json> <out_dir>
Output: <out_dir>/reel.mp4, <out_dir>/cover.jpg (thumbnail, also the video's first frame) and <out_dir>/caption.txt
Needs:  ffmpeg, Pillow, numpy, soundfile, kokoro-onnx, and the Kokoro model files
        (path in env KOKORO_DIR, default /home/claude/tts: kokoro.onnx + voices-v1.0.bin)
"""
import json, os, sys, subprocess, shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30
FONT_DIR = os.path.join(HERE, "fonts")
_fc = {}
def font(kind, size):
    key = (kind, size)
    if key not in _fc:
        _fc[key] = ImageFont.truetype(os.path.join(FONT_DIR, "Poppins-%s.ttf" % kind), size)
    return _fc[key]
PB = lambda s: font("Bold", s)
PM = lambda s: font("Medium", s)

GREEN = (16, 124, 65); DARK = (12, 40, 26); BG = (243, 247, 244)
YEL = (255, 196, 0); GREY = (110, 120, 115); LINE = (214, 222, 217)
WHITE = (255, 255, 255); RED = (220, 60, 60)

def ease(x):
    x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def prog(t, a, b): return ease((t - a) / max(1e-6, (b - a)))

def fit(d, text, kind, size, maxw):
    f = font(kind, size)
    while size > 20 and d.textlength(text, font=f) > maxw:
        size -= 2; f = font(kind, size)
    return f

def atext(d, xy, text, f, rgb, alpha=1.0):
    """Pillow ignores fill alpha for text, so fade by pasting through a mask."""
    if not text or alpha <= 0.004: return
    rgb = tuple(rgb[:3])
    if alpha >= 0.996:
        d.text(xy, text, font=f, fill=rgb); return
    im = d._image
    x0, y0, x1, y1 = [int(v) for v in d.textbbox(xy, text, font=f)]
    x0 -= 2; y0 -= 2; x1 += 2; y1 += 2
    if x1 <= x0 or y1 <= y0: return
    mask = Image.new("L", (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(mask).text((xy[0] - x0, xy[1] - y0), text, font=f, fill=int(255 * alpha))
    im.paste(Image.new("RGB", mask.size, rgb), (x0, y0), mask)

def ctext(d, y, text, kind, size, fill, alpha=1.0, maxw=960):
    f = fit(d, text, kind, size, maxw)
    w = d.textlength(text, font=f)
    atext(d, ((W - w) / 2, y), text, f, fill, max(0, min(1, alpha)))

# ------------------------------------------------------------------ voice
EDGE_VOICE = "hi-IN-MadhurNeural"   # natural Microsoft male Hindi voice (needs internet + WebSocket, e.g. GitHub Actions)

def edge_tts_audio(text, out_mp3, rate):
    import asyncio, edge_tts
    async def go():
        await edge_tts.Communicate(text, os.environ.get("EDGE_VOICE", EDGE_VOICE), rate=rate).save(out_mp3)
    for attempt in range(3):
        try:
            asyncio.run(go())
            if os.path.getsize(out_mp3) > 1000: return
        except Exception as e:
            print("edge-tts attempt %d failed: %s" % (attempt + 1, e))
    raise RuntimeError("edge-tts failed")

SARVAM_URL = "https://api.sarvam.ai/text-to-speech"

def sarvam_tts_audio(text, out_wav, pace):
    """Sarvam AI Bulbul (natural Indian voice). Needs env SARVAM_API_KEY. Max ~500 chars per request."""
    import base64, urllib.request, urllib.error
    key = os.environ.get("SARVAM_API_KEY")
    if not key: raise RuntimeError("SARVAM_API_KEY not set")
    model = os.environ.get("SARVAM_MODEL", "bulbul:v4-flash")
    speaker = os.environ.get("SARVAM_SPEAKER", "shubh_enhi_companion")
    chunks, cur = [], ""
    for part in text.replace("\u0964", ".").split(". "):
        part = part.strip()
        if not part: continue
        if cur and len(cur) + len(part) + 2 > 450: chunks.append(cur); cur = part
        else: cur = (cur + ". " + part) if cur else part
    if cur: chunks.append(cur)
    pieces = []
    for i, ch in enumerate(chunks):
        body = None; last = ""
        for lang_field in ("target_language_code", "language_code"):
            req = {"text": ch, lang_field: "hi-IN", "speaker": speaker, "model": model, "pace": float(pace)}
            rq = urllib.request.Request(SARVAM_URL, data=json.dumps(req).encode("utf-8"), method="POST",
                                        headers={"api-subscription-key": key, "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(rq, timeout=60) as resp: body = json.loads(resp.read().decode("utf-8")); break
            except urllib.error.HTTPError as e:
                last = "HTTP %d: %s" % (e.code, e.read().decode("utf-8", "replace")[:300])
                if e.code not in (400, 422): break
        if body is None: raise RuntimeError("Sarvam failed: " + last)
        pth = out_wav + ".%d.wav" % i
        with open(pth, "wb") as f: f.write(base64.b64decode(body["audios"][0]))
        pieces.append(pth)
    with open(out_wav + ".txt", "w") as f:
        for pth in pieces: f.write("file '%s'\n" % os.path.abspath(pth))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", out_wav + ".txt", out_wav], check=True)

def decode_audio(path, sr):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()

def make_voice(spec, workdir):
    """TTS_ENGINE=edge -> Microsoft neural voice (falls back to Kokoro if it fails); default kokoro (offline)."""
    eng = os.environ.get("TTS_ENGINE", "kokoro").lower()
    order = {"sarvam": ["sarvam", "edge"], "edge": ["edge"]}.get(eng, [])
    for e in order:
        try:
            return make_voice_any(spec, workdir, e)
        except Exception as ex:
            print("WARNING: %s voice failed (%s), trying the next one" % (e, ex))
    return make_voice_any(spec, workdir, "kokoro")

def make_voice_any(spec, workdir, engine):
    import soundfile as sf
    # Male Hindi voice, quick and energetic (like popular Excel reels). Override with spec "voice": {"mix": {...}, "speed": x}
    vcfg = spec.get("voice", {})
    if engine == "kokoro":
        from kokoro_onnx import Kokoro
        kd = os.environ.get("KOKORO_DIR", "/home/claude/tts")
        k = Kokoro(os.path.join(kd, "kokoro.onnx"), os.path.join(kd, "voices-v1.0.bin"))
        mix = vcfg.get("mix", {"hm_omega": 0.7, "hm_psi": 0.3})
        style = sum(k.get_voice_style(n) * w for n, w in mix.items())
        speed = float(vcfg.get("speed", 1.12))
    print("voice engine:", engine)
    LEAD, TAIL, SR = 0.18, 0.32, 24000
    track = []; timing = []; tg = 0.0
    for sc in spec["scenes"]:
        segs = sc["say"]
        if engine == "sarvam":
            wv = os.path.join(workdir, "tts_%02d.wav" % len(track))
            sarvam_tts_audio(" ".join(segs), wv, vcfg.get("sarvam_pace", 1.1))
            sr = SR; a = decode_audio(wv, SR)
        elif engine == "edge":
            mp3 = os.path.join(workdir, "tts_%02d.mp3" % len(track))
            edge_tts_audio(" ".join(segs), mp3, vcfg.get("edge_rate", "+6%"))
            sr = SR; a = decode_audio(mp3, SR)
        else:
            a, sr = k.create(" ".join(segs), voice=style, speed=speed, lang="hi")
        nz = np.where(np.abs(a) > 0.008)[0]
        if len(nz): a = a[max(0, nz[0] - int(0.02 * sr)): nz[-1] + int(0.05 * sr)]
        L = len(a) / sr
        tot = float(sum(len(s) for s in segs)); acc = 0; cues = []
        for s in segs:
            st = LEAD + L * acc / tot; acc += len(s)
            cues.append([st, LEAD + L * acc / tot])
        fd = int(0.02 * sr); a[:fd] *= np.linspace(0, 1, fd); a[-fd:] *= np.linspace(1, 0, fd)
        dur = LEAD + L + TAIL + sc.get("extra_hold", 0)
        x = np.concatenate([np.zeros(int(LEAD * SR)), a])
        x = np.pad(x, (0, max(0, int(dur * SR) - len(x))))[:int(dur * SR)]
        track.append(x)
        timing.append({"start": tg, "dur": dur, "cues": cues})
        tg += dur
    v = np.concatenate(track); v = v / (np.max(np.abs(v)) + 1e-9) * 0.95
    sf.write(os.path.join(workdir, "voice.wav"), v, SR)
    with open(os.path.join(workdir, "engine.txt"), "w") as f: f.write(engine)
    return timing

# ------------------------------------------------------------------ drawing
def base(spec):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im, "RGBA")
    tag = "EXCEL TIP #%s" % spec.get("tip_no", "")
    f = PB(36); tw = d.textlength(tag, font=f)
    d.rounded_rectangle((60, 90, 60 + tw + 70, 160), 35, fill=GREEN)
    d.text((95, 101), tag, font=f, fill=WHITE)
    lab = spec.get("tag", "")
    f2 = fit(d, lab, "Medium", 36, 420)
    d.text((W - 60 - d.textlength(lab, font=f2), 105), lab, font=f2, fill=GREY)
    return im, d

def col_widths(d, headers, rows, total=900):
    n = len(headers)
    lens = []
    for c in range(n):
        m = len(headers[c])
        for r in rows:
            if c < len(r): m = max(m, len(str(r[c])))
        lens.append(max(6, m))
    s = float(sum(lens))
    w = [total * l / s for l in lens]
    mn = total * 0.22
    for i in range(n):
        if w[i] < mn: w[i] = mn
    k = total / sum(w)
    return [x * k for x in w]

def grid(d, y0, headers, rows, sel=None, filled=None, flash=1.0, typing=None, refs=False):
    """rows: list of list of str. filled: dict (r,c)->value drawn green bold.
    typing: (r,c,text,cursor)"""
    filled = filled or {}
    x0 = 150 if refs else 90
    ws = col_widths(d, headers, rows, 840 if refs else 900); rh = 110
    nr = len(rows)
    x2 = x0 + sum(ws)
    d.rounded_rectangle((x0 - 10, y0 - 10, x2 + 10, y0 + rh * (nr + 1) + 10), 24, fill=WHITE, outline=LINE, width=3)
    d.rectangle((x0, y0, x2, y0 + rh), fill=GREEN)
    xs = [x0]
    for w in ws: xs.append(xs[-1] + w)
    for c, h in enumerate(headers):
        f = fit(d, h, "Bold", 40, ws[c] - 40)
        d.text((xs[c] + 22, y0 + 30), h, font=f, fill=WHITE)
    for r in range(nr):
        y = y0 + rh * (r + 1)
        d.line((x0, y, x2, y), fill=LINE, width=2)
        for c in range(len(headers)):
            if (r, c) in filled:
                d.rectangle((xs[c] + 2, y + 2, xs[c + 1] - 2, y + rh - 2), fill=(220, 242, 228, int(255 * flash)))
                v = str(filled[(r, c)]); f = fit(d, v, "Bold", 40, ws[c] - 40)
                d.text((xs[c] + 22, y + 32), v, font=f, fill=GREEN)
            elif typing and typing[0] == r and typing[1] == c:
                v = typing[2]; f = fit(d, v if v else "x", "Medium", 40, ws[c] - 40)
                d.text((xs[c] + 22, y + 32), v, font=f, fill=DARK)
                if typing[3]:
                    cx = xs[c] + 22 + d.textlength(v, font=f) + 4
                    d.rectangle((cx, y + 34, cx + 4, y + 84), fill=DARK)
            else:
                v = str(rows[r][c]) if c < len(rows[r]) else ""
                if v:
                    f = fit(d, v, "Medium", 40, ws[c] - 40)
                    d.text((xs[c] + 22, y + 32), v, font=f, fill=DARK)
    for c in range(1, len(headers)):
        d.line((xs[c], y0, xs[c], y0 + rh * (nr + 1)), fill=LINE, width=2)
    if refs:
        for c in range(len(headers)):
            L = chr(65 + c); lw = d.textlength(L, font=PB(34))
            d.text((xs[c] + (ws[c] - lw) / 2, y0 - 58), L, font=PB(34), fill=GREY)
        for r in range(nr + 1):
            n = str(r + 1); nw = d.textlength(n, font=PB(34))
            d.text((x0 - 30 - nw, y0 + rh * r + 36), n, font=PB(34), fill=GREY)
    if sel is not None:
        r, c = sel; y = y0 + rh * (r + 1)
        d.rectangle((xs[c], y, xs[c + 1], y + rh), outline=GREEN, width=6)
    return y0 + rh * (nr + 1)

def fbar(d, y, text, cursor):
    d.rounded_rectangle((80, y, W - 80, y + 90), 18, fill=WHITE, outline=LINE, width=3)
    d.text((110, y + 18), "fx", font=PB(42), fill=GREEN)
    d.line((185, y + 15, 185, y + 75), fill=LINE, width=3)
    f = fit(d, text if text else "x", "Medium", 42, W - 80 - 215 - 20)
    d.text((210, y + 20), text, font=f, fill=DARK)
    if cursor:
        cx = 210 + d.textlength(text, font=f) + 4
        d.rectangle((cx, y + 22, cx + 4, y + 70), fill=DARK)

def keycaps(d, cx, y, labels, press=0.0):
    off = int(12 * press); f = PB(64)
    widths = [max(150, int(d.textlength(l, font=f)) + 70) for l in labels]
    total = sum(widths) + 90 * (len(labels) - 1)
    x = cx - total / 2
    for i, l in enumerate(labels):
        w = widths[i]
        d.rounded_rectangle((x, y + 16, x + w, y + 166), 28, fill=(40, 50, 45))
        d.rounded_rectangle((x, y + off, x + w, y + 150 + off), 28, fill=WHITE, outline=(40, 50, 45), width=5)
        tw = d.textlength(l, font=f)
        d.text((x + (w - tw) / 2, y + 30 + off), l, font=f, fill=DARK)
        x += w
        if i < len(labels) - 1:
            d.text((x + 28, y + 30), "+", font=f, fill=GREY); x += 90

# ------------------------------------------------------------------ scene types
def cue(T, i, k=0):
    c = T["cues"]
    if i < len(c): return c[i][k]
    return c[-1][1] if c else 0.3

def type_window(sc, T):
    a = cue(T, 1) - 0.05; b = cue(T, 1, 1)
    n = max(1, len(sc["text"]))
    step = min(0.12, max(0.04, (b - a) / n))
    return a, step

def keys_press_time(T): return cue(T, 1, 1) - 0.35

def draw_hook(sc, T, t, spec):
    im, d = base(spec)
    lines = sc["lines"]; n = len(lines)
    c0, c0e = cue(T, 0), cue(T, 0, 1)
    y0 = 760 - n * 65
    for i, l in enumerate(lines):
        st = c0 - 0.1 + i * (c0e - c0) / max(1, n)
        aa = prog(t, st, st + 0.45)
        col = RED if i == n - 1 else DARK
        ctext(d, y0 + i * 130 + (1 - aa) * 60, l, "Bold", 86, col, aa)
    box = sc.get("box")
    if box:
        b = prog(t, cue(T, 1) - 0.1, cue(T, 1) + 0.35); dy = (1 - b) * 80
        bh = 60 + 82 * len(box)
        d.rounded_rectangle((120, 1080 + dy, W - 120, 1080 + bh + dy), 40, fill=YEL + (int(255 * b),))
        for i, l in enumerate(box):
            ctext(d, 1110 + i * 82 + dy, l, "Bold", 66, DARK, b, maxw=780)
    return im

def draw_table(sc, T, t, spec):
    im, d = base(spec)
    ctext(d, 260, sc.get("title", ""), "Bold", 76, DARK, prog(t, cue(T, 0) - 0.1, cue(T, 0) + 0.4))
    ctext(d, 360, sc.get("subtitle", ""), "Medium", 46, GREY, prog(t, cue(T, 0) + 0.8, cue(T, 0) + 1.3))
    bot = grid(d, 520 + int((1 - prog(t, 0.1, 0.8)) * 100), sc["headers"], sc["rows"], refs=sc.get("refs", False))
    note = sc.get("note") or []
    if note:
        b = prog(t, cue(T, 1) - 0.1, cue(T, 1) + 0.35)
        ctext(d, bot + 90, note[0], "Bold", 60, RED, b)
        if len(note) > 1:
            m = (cue(T, 1) + cue(T, 1, 1)) / 2
            ctext(d, bot + 170, note[1], "Medium", 56, GREY, prog(t, m, m + 0.4))
    return im

def draw_type(sc, T, t, spec):
    im, d = base(spec)
    ctext(d, 260, sc.get("step", ""), "Bold", 60, GREEN)
    ctext(d, 350, sc.get("title", ""), "Bold", 64, DARK)
    text = sc["text"]; r, c = sc["cell"]
    a, step = type_window(sc, T)
    k = 0 if t < a else min(len(text), int((t - a) / step) + 1)
    done_t = a + step * len(text) + 0.35
    cur = (int(t * 3) % 2 == 0)
    is_formula = text.startswith("=")
    gy = 520
    if is_formula:
        fbar(d, 460, text[:k], cur and k < len(text) + 1 and t < done_t)
        gy = 590
    filled = {}
    typing = (r, c, text[:k], cur)
    if is_formula and t >= done_t and sc.get("result") is not None:
        filled[(r, c)] = sc["result"]; typing = None
    elif is_formula:
        typing = (r, c, text[:k] if k else "", cur and t < done_t)
    bot = grid(d, gy + (40 if sc.get("refs") else 0), sc["headers"], sc["rows"], sel=(r, c), filled=filled, typing=typing, refs=sc.get("refs", False))
    if sc.get("note"):
        ctext(d, bot + 90, sc["note"], "Medium", 56, GREY, prog(t, cue(T, 2) - 0.1, cue(T, 2) + 0.4))
    return im

def draw_keys(sc, T, t, spec):
    im, d = base(spec)
    ctext(d, 260, sc.get("step", ""), "Bold", 60, GREEN)
    ctext(d, 350, sc.get("title", ""), "Bold", 62, DARK)
    pr = keys_press_time(T); fs = pr + 0.3
    fills = sc.get("fill", [])
    filled = {}; flash = 1.0
    if t > fs:
        nshow = min(len(fills), int((t - fs) / 0.15) + 1)
        for f in fills[:nshow]: filled[(f[0], f[1])] = f[2]
        flash = max(0.0, 1 - (t - fs - 0.9) / 1.5) if t > fs + 0.9 else 1.0
    sel = tuple(sc["sel"]) if (sc.get("sel") and t < fs) else None
    bot = grid(d, 520 + (40 if sc.get("refs") else 0), sc["headers"], sc["rows"], sel=sel, filled=filled, flash=flash, refs=sc.get("refs", False))
    kp = prog(t, cue(T, 1) - 0.1, cue(T, 1) + 0.3)
    press = 1.0 if pr < t < pr + 0.4 else 0.0
    if kp > 0 and sc.get("keys"):
        keycaps(d, W / 2, bot + 60 + int((1 - kp) * 60), sc["keys"], press)
    if sc.get("done"):
        ctext(d, bot + 290, sc["done"], "Bold", 60, GREEN, prog(t, cue(T, 2) - 0.1, cue(T, 2) + 0.4))
    return im

def draw_list(sc, T, t, spec):
    im, d = base(spec)
    big = sc.get("big", [])
    cols = [DARK, GREEN]
    for i, b in enumerate(big[:2]):
        ctext(d, 380 + i * 130, b, "Bold", 100, cols[i % 2], prog(t, cue(T, i) - 0.1, cue(T, i) + 0.4))
    nb = len(big[:2])
    ctext(d, 760, sc.get("sub", ""), "Medium", 58, GREY, prog(t, cue(T, nb) - 0.1, cue(T, nb) + 0.4))
    for i, it in enumerate(sc.get("items", [])[:4]):
        ci = nb + 1 + i
        e = prog(t, cue(T, ci) - 0.1, cue(T, ci) + 0.35); dy = (1 - e) * 40
        y = 880 + i * 130
        d.rounded_rectangle((140, y + dy, W - 140, y + 100 + dy), 26, fill=WHITE + (int(255 * e),), outline=GREEN + (int(255 * e),), width=4)
        f = fit(d, it, "Medium", 46, W - 380)
        atext(d, (190, y + 22 + dy), it, f, DARK, e)
    return im

def draw_cta(sc, T, t, spec):
    im = Image.new("RGB", (W, H), GREEN); d = ImageDraw.Draw(im, "RGBA")
    ctext(d, 600, "Save karo", "Bold", 110, WHITE, prog(t, cue(T, 0) - 0.2, cue(T, 0) + 0.3))
    ctext(d, 740, "kaam aayega!", "Bold", 110, YEL, prog(t, cue(T, 0) + 0.6, cue(T, 0) + 1.0))
    b = prog(t, cue(T, 1) - 0.1, cue(T, 1) + 0.4)
    ctext(d, 1000, "Daily Excel & MIS tips", "Medium", 60, WHITE, b)
    ctext(d, 1080, "ke liye Follow karo", "Medium", 60, WHITE, b)
    c = prog(t, cue(T, 1, 1) - 0.8, cue(T, 1, 1) - 0.3)
    d.rounded_rectangle((300, 1260, W - 300, 1380), 60, fill=WHITE + (int(255 * c),))
    ctext(d, 1282, "FOLLOW", "Bold", 64, GREEN, c)
    return im

COVER_SEC = 0.5  # the cover is shown as the video's first frames, so Instagram/gallery use it as thumbnail

def draw_cover(spec):
    """Thumbnail: key text kept inside the centre 1080x1350 area so the profile grid crop shows it."""
    im = Image.new("RGB", (W, H), GREEN); d = ImageDraw.Draw(im, "RGBA")
    for x in range(0, W, 120): d.line((x, 0, x, H), fill=(255, 255, 255, 18), width=2)
    for y in range(0, H, 80): d.line((0, y, W, y), fill=(255, 255, 255, 18), width=2)
    pill = "EXCEL TIP #%s" % spec.get("tip_no", "")
    f = PB(48); tw = d.textlength(pill, font=f)
    d.rounded_rectangle(((W - tw) / 2 - 45, 470, (W + tw) / 2 + 45, 560), 45, fill=WHITE)
    d.text(((W - tw) / 2, 482), pill, font=f, fill=GREEN)
    tag = spec.get("tag", "")
    ft = fit(d, tag, "Bold", 150, 820); bw = d.textlength(tag, font=ft)
    d.rounded_rectangle(((W - bw) / 2 - 60, 650, (W + bw) / 2 + 60, 880), 50, fill=YEL)
    tb = d.textbbox((0, 0), tag, font=ft)
    d.text(((W - bw) / 2, 765 - (tb[1] + tb[3]) / 2), tag, font=ft, fill=DARK)
    lines = spec.get("cover") or next((sc["lines"] for sc in spec["scenes"] if sc["type"] == "hook"), [])
    lines = lines[:3]
    for i, l in enumerate(lines):
        ctext(d, 970 + i * 115, l, "Bold", 84, YEL if (i == len(lines) - 1 and len(lines) > 1) else WHITE, maxw=940)
    ctext(d, 1380, "Save karo  |  Follow karo", "Medium", 50, (220, 240, 228))
    return im

DRAW = {"hook": draw_hook, "table": draw_table, "type": draw_type, "keys": draw_keys,
        "list": draw_list, "cta": draw_cta}

# ------------------------------------------------------------------ audio
def make_music_sfx(spec, timing, workdir):
    import wave
    SR = 44100
    DUR = timing[-1]["start"] + timing[-1]["dur"]
    N = int(SR * DUR); out = np.zeros(N)
    rng = np.random.default_rng(7)
    def tt(dd): return np.arange(int(SR * dd)) / SR
    def add(sig, at, gain=1.0):
        i = int(at * SR); j = min(N, i + len(sig))
        if 0 <= i < N: out[i:j] += sig[:j - i] * gain
    def note(f, dd, harm=(1, .5, .25), att=.02, rel=.3):
        t = tt(dd); s = sum(a * np.sin(2 * np.pi * f * (k + 1) * t) for k, a in enumerate(harm))
        return s * np.minimum(1, t / att) * np.exp(-t / rel)
    def mf(m): return 440 * 2 ** ((m - 69) / 12.0)
    beat = 60 / 112.0; bar = beat * 4
    chords = [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]]; bass = [36, 31, 33, 29]
    for b in range(int(DUR / bar) + 1):
        t0 = b * bar; c = chords[b % 4]
        for k in range(8):
            add(note(mf(c[[0, 1, 2, 1, 0, 2, 1, 2][k]] + 12), .5, (1, .3, .1), .005, .18), t0 + k * beat / 2, .10)
        for m in c: add(note(mf(m), bar, (1, .2), .3, 1.2), t0, .05)
        for k in range(4):
            add(note(mf(bass[b % 4]), beat, (1, .4), .01, .25), t0 + k * beat, .22)
            kt = tt(.25); add(np.sin(2 * np.pi * (50 + 90 * np.exp(-kt * 30)) * kt) * np.exp(-kt * 12), t0 + k * beat, .45)
            ht = tt(.06); hat = rng.standard_normal(len(ht)) * np.exp(-ht * 70)
            add(np.diff(hat, prepend=0), t0 + k * beat + beat / 2, .10)
        for k in (1, 3):
            st = tt(.2); add(rng.standard_normal(len(st)) * np.exp(-st * 20), t0 + k * beat, .08)
    env = np.ones(N); fi = int(.3 * SR); fo = int(1.5 * SR)
    env[:fi] = np.linspace(0, 1, fi); env[-fo:] = np.linspace(1, 0, fo); out *= env
    def whoosh(dd=.45):
        t = tt(dd); n = np.convolve(rng.standard_normal(len(t)), np.ones(12) / 12, "same")
        return n * np.sin(np.pi * t / dd) ** 2
    def click():
        t = tt(.04); return rng.standard_normal(len(t)) * np.exp(-t * 180) + np.sin(2 * np.pi * 1800 * t) * np.exp(-t * 120)
    def pop(f=900):
        t = tt(.12); return np.sin(2 * np.pi * (f + 600 * np.exp(-t * 40)) * t) * np.exp(-t * 30)
    def ding(): return note(1318.5, 1.0, (1, .3, .2), .002, .35) + note(1975.5, 1.0, (1,), .002, .3) * .5
    for i, (sc, T) in enumerate(zip(spec["scenes"], timing)):
        S = T["start"]; ty = sc["type"]
        if i > 0: add(whoosh(), S - .25, .5)
        if ty == "hook":
            add(pop(700), S + cue(T, 0) - .1, .4)
            if sc.get("box"): add(pop(700), S + cue(T, 1) - .1, .5)
        elif ty == "table" and sc.get("note"):
            add(pop(500), S + cue(T, 1) - .1, .4)
        elif ty == "type":
            a, step = type_window(sc, T)
            for k in range(len(sc["text"])): add(click(), S + a + step * k, .45)
            if sc.get("result") is not None: add(pop(1000), S + a + step * len(sc["text"]) + .35, .35)
        elif ty == "keys":
            pr = S + keys_press_time(T)
            add(click() * 1.5, pr, .9); add(pop(300), pr, .5)
            for k in range(len(sc.get("fill", []))): add(pop(900 + 120 * (k % 6)), pr + .3 + .15 * k, .35)
            if sc.get("done"): add(ding(), S + cue(T, 2) - .1, .35)
        elif ty == "list":
            nb = len(sc.get("big", [])[:2])
            for k in range(len(sc.get("items", [])[:4])): add(pop(800), S + cue(T, nb + 1 + k) - .1, .3)
        elif ty == "cta":
            add(ding(), S + cue(T, 1, 1) - .8, .3)
    out = out / (np.max(np.abs(out)) + 1e-9) * 0.89
    pcm = (out * 32767).astype(np.int16)
    with wave.open(os.path.join(workdir, "music.wav"), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(np.repeat(pcm[:, None], 2, axis=1).tobytes())

# ------------------------------------------------------------------ video
def render_scene(path, fn, dur):
    tmp = path[:-4] + ".tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "18", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for i in range(int(round(dur * FPS))):
        p.stdin.write(fn(i / float(FPS)).tobytes())
    p.stdin.close()
    if p.wait() != 0: raise SystemExit("ffmpeg failed on " + path)
    os.replace(tmp, path)

def main(spec_path, out_dir, preview=False):
    spec = json.load(open(spec_path, encoding="utf-8"))
    out_dir = os.path.abspath(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    work = os.path.join(out_dir, "_work"); os.makedirs(work, exist_ok=True)
    for sc in spec["scenes"]:
        if sc["type"] not in DRAW: raise SystemExit("unknown scene type: " + sc["type"])
    timing = make_voice(spec, work)
    cover = draw_cover(spec)
    cover.save(os.path.join(out_dir, "cover.jpg"), quality=92)
    if preview:
        ims = [cover.resize((360, 640))]
        for sc, T in zip(spec["scenes"], timing):
            ims.append(DRAW[sc["type"]](sc, T, T["dur"] - 0.3, spec).resize((360, 640)))
        sheet = Image.new("RGB", (360 * len(ims), 640))
        for i, im in enumerate(ims): sheet.paste(im, (i * 360, 0))
        sheet.save(os.path.join(out_dir, "preview.png")); print("preview saved"); return
    make_music_sfx(spec, timing, work)
    names = [os.path.join(work, "s_cover.mp4")]
    render_scene(names[0], lambda t: cover, COVER_SEC)
    for i, (sc, T) in enumerate(zip(spec["scenes"], timing)):
        p = os.path.join(work, "s%02d.mp4" % i)
        render_scene(p, (lambda sc_, T_: lambda t: DRAW[sc_["type"]](sc_, T_, t, spec))(sc, T), T["dur"])
        names.append(p)
    with open(os.path.join(work, "list.txt"), "w") as f:
        for p in names: f.write("file '%s'\n" % p)
    silent = os.path.join(work, "silent.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i",
                    os.path.join(work, "list.txt"), "-c", "copy", silent], check=True)
    mix = os.path.join(work, "mix.wav")
    eng = open(os.path.join(work, "engine.txt")).read().strip() if os.path.exists(os.path.join(work, "engine.txt")) else "kokoro"
    vchain = ("aresample=44100,highpass=f=90,lowpass=f=9000,equalizer=f=200:t=q:w=1:g=2,equalizer=f=3500:t=q:w=1.5:g=-2,"
              "deesser=i=0.4,aecho=0.8:0.5:35|60:0.12|0.07,acompressor=threshold=-20dB:ratio=2.5:attack=10:release=150,")
    if eng != "kokoro":  # natural voices: no echo/EQ colouring, only gentle levelling
        vchain = "aresample=44100,highpass=f=70,acompressor=threshold=-18dB:ratio=2:attack=10:release=150,"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(work, "music.wav"), "-i", os.path.join(work, "voice.wav"),
        "-filter_complex",
        "[1:a]" + vchain +
        "pan=stereo|c0=c0|c1=c0,volume=1.6,asplit=2[v1][v2];[0:a]volume=0.5[m];"
        "[m][v1]sidechaincompress=threshold=0.05:ratio=3:attack=20:release=250[md];"
        "[md][v2]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9[a]",
        "-map", "[a]", "-ar", "44100", mix], check=True)
    final = os.path.join(out_dir, "reel.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", mix, "-map", "0:v", "-map", "1:a",
                    "-af", "adelay=%d:all=1" % int(COVER_SEC * 1000),
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", final], check=True)
    with open(os.path.join(out_dir, "caption.txt"), "w", encoding="utf-8") as f:
        f.write(spec["caption"].strip() + "\n")
    shutil.rmtree(work)
    print("done", final, round(COVER_SEC + timing[-1]["start"] + timing[-1]["dur"], 1), "sec")

if __name__ == "__main__":
    if len(sys.argv) < 3: raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2], preview=("--preview" in sys.argv))
