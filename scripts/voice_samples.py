"""Make short voice-only samples listed in samples/voices.json -> samples/out/<name>.mp3 (runs in GitHub Actions)."""
import asyncio, json, os, edge_tts
cfg = json.load(open("samples/voices.json", encoding="utf-8"))
os.makedirs("samples/out", exist_ok=True)
async def go():
    for s in cfg:
        await edge_tts.Communicate(s["text"], s["voice"], rate=s.get("rate", "+0%")).save("samples/out/%s.mp3" % s["name"])
        print("ok", s["name"])
asyncio.run(go())
