"""Writes reels/<id>/index.html: a static download page (video, cover, caption copy) served by GitHub Pages.
Usage: python3 scripts/make_page.py <reel_dir> [<reel_dir> ...]   (needs spec.json + caption.txt in the dir)"""
import html, json, os, sys

PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Excel Tip #{tip} - {topic}</title>
<style>
body{{margin:0;background:#eef5f0;font-family:Arial,sans-serif;color:#0c281a}}
.hd{{background:#fff;padding:14px 18px;border-bottom:1px solid #dde5df;font-weight:bold;color:#107C41}}
.card{{background:#fff;border-top:5px solid #107C41;border-radius:10px;margin:16px auto;max-width:520px;padding:16px}}
video{{width:100%;max-height:65vh;border-radius:8px;background:#000}}
img{{width:45%;border-radius:8px;display:block;margin:10px auto 0}}
textarea{{width:100%;box-sizing:border-box;height:170px;font-size:13px;background:#f3f7f4;border:1px solid #dde5df;border-radius:8px;padding:10px}}
.btn{{display:block;width:100%;box-sizing:border-box;text-align:center;border:0;border-radius:8px;padding:13px;font-size:15px;font-weight:bold;cursor:pointer;margin:8px 0;text-decoration:none}}
.ok{{background:#107C41;color:#fff}}.sec{{background:#fff;color:#107C41;border:2px solid #107C41}}
ol{{padding-left:20px;font-size:14px;line-height:1.6}}#msg{{margin-top:6px;font-weight:bold;color:#107C41}}
</style></head><body>
<div class="hd">Excel Reels - Post this reel</div>
<div class="card">
<div style="font-size:12px;color:#107C41;font-weight:bold">EXCEL TIP #{tip}</div>
<h3 style="margin:6px 0 10px">{topic}</h3>
<video controls playsinline preload="metadata" poster="cover.jpg" src="reel.mp4"></video>
<a class="btn ok" href="reel.mp4" download="Excel_Tip_{tip}.mp4">1. Download video</a>
<img src="cover.jpg" alt="Cover">
<a class="btn sec" href="cover.jpg" download="Excel_Tip_{tip}_cover.jpg">Download cover (thumbnail)</a>
<p style="font-weight:bold;margin:14px 0 6px">Caption</p>
<textarea id="cap" readonly>{caption}</textarea>
<button class="btn sec" onclick="copyCap()">2. Copy caption</button>
<div id="msg"></div>{code}
<div id="act" style="display:none;margin-top:14px;border-top:1px solid #dde5df;padding-top:12px">
<p style="font-weight:bold;margin:0 0 6px">Auto-upload to Instagram</p>
<button class="btn ok" id="b1" onclick="act('approve')">Approve &amp; Post</button>
<button class="btn sec" id="b3" onclick="act('posted')">I posted it myself (Mark as Posted)</button>
<button class="btn" id="b2" style="background:#e9ecea;color:#333" onclick="act('reject')">Reject</button>
<div id="amsg" style="font-weight:bold;margin-top:8px"></div>
</div>
<ol><li>Download the video (if it opens in a new tab: browser menu / &#8942; / Share &rarr; Download or Save Video).</li>
<li>Copy the caption.</li>
<li>Instagram app &rarr; <b>+</b> &rarr; <b>Reel</b> &rarr; pick the video &rarr; Next &rarr; (optional) <b>Edit cover &rarr; Add from camera roll</b> &rarr; paste caption &rarr; Share.</li></ol>
</div>
<script>
function copyCap(){{var t=document.getElementById("cap"),m=document.getElementById("msg");
function fallback(){{t.removeAttribute("readonly");t.focus();t.select();t.setSelectionRange(0,99999);var ok=false;
try{{ok=document.execCommand("copy");}}catch(e){{}}t.setAttribute("readonly","readonly");
m.innerHTML=ok?"Caption copied.":"Select the caption text and copy it manually.";}}
if(navigator.clipboard&&window.isSecureContext){{navigator.clipboard.writeText(t.value).then(function(){{m.innerHTML="Caption copied.";}},fallback);}}else{{fallback();}}}}
var Q=new URLSearchParams(location.search),API=Q.get("api"),K=Q.get("k"),ID=Q.get("id");
if(API&&K&&ID&&/^https:\/\/script\.google\.com\//.test(API)){{document.getElementById("act").style.display="block";call("status").then(function(r){{
if(r.ok)document.getElementById("amsg").innerHTML="Status: "+r.msg;}});}}
function call(a){{return fetch(API+"?action="+a+"&id="+encodeURIComponent(ID)+"&k="+encodeURIComponent(K),{{credentials:"omit",redirect:"follow"}})
.then(function(r){{return r.text();}}).then(function(t){{try{{return JSON.parse(t);}}catch(e){{return {{ok:false,error:"Unexpected reply from Apps Script"}};}}}})
.catch(function(e){{return {{ok:false,error:String(e)}};}});}}
function act(a){{var m=document.getElementById("amsg"),bs=["b1","b2","b3"].map(function(x){{return document.getElementById(x);}});
if(a==="reject"&&!confirm("Reject this reel?"))return;
bs.forEach(function(b){{b.disabled=true;}});
m.innerHTML=a==="approve"?"Uploading to Instagram... 1-3 min, keep this page open.":"Saving...";
call(a).then(function(r){{m.innerHTML=r.ok?r.msg:"Error: "+r.error;if(!r.ok)bs.forEach(function(b){{b.disabled=false;}});}});}}
</script></body></html>
"""

def make(d):
    spec = json.load(open(os.path.join(d, "spec.json"), encoding="utf-8"))
    cap = open(os.path.join(d, "caption.txt"), encoding="utf-8").read().strip()
    e = lambda s: html.escape(str(s), quote=True)
    code = "".join('<a class="btn sec" href="code/%s.txt" target="_blank">Code for DMs: %s</a>' % (n, n) for n in ("Code.gs", "Index.html")
                   if os.path.exists(os.path.join(d, "code", n + ".txt")))
    with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
        f.write(PAGE.format(tip=e(spec.get("tip_no", "")), topic=e(spec.get("topic", "")), caption=e(cap), code=code))

if __name__ == "__main__":
    for d in sys.argv[1:]: make(d)
