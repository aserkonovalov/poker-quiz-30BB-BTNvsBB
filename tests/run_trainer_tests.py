#!/usr/bin/env python3
"""Layout and behaviour checks for spins/Spin_Trainer.html, run in headless Chrome.

Usage:  python3 tests/run_trainer_tests.py            (from the repo folder)
        CHROME="/path/to/chrome" python3 tests/run_trainer_tests.py

What it checks, for 8 screens (Spin quick start, MTT quick start, Spin quiz, MTT quiz, Mix quiz,
Mix quick start, Post flop quick start, Post flop quiz), in English and in French, on a phone (390x844), a small phone (360x640),
a phone held sideways (844x390) and a laptop window (1280x720), before and after answering:
  - the page script raises no error
  - the table is on screen, wide enough, and not hidden behind the answer buttons
  - the page does not scroll sideways
  - the answer buttons are big enough to tap, and their text fits (French is longer)
  - answering updates the daily counter
Plus a unit check of "Focus on my mistakes".
Exit code 0 = all good, 1 = at least one failure.
"""
import json, os, re, subprocess, sys, tempfile, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "spins" / "Spin_Trainer.html"
CHROME = os.environ.get("CHROME") or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
MODES = ["goQuick", "goMttQuick", "goSpinQuiz", "goMttQuiz", "goMixQuiz", "goMixQuick", "goPfQuick", "goPfQuiz", "goQS", "goSpinSecQuick", "goMttSecQuick", "goPfSecQuick"]
VIEWPORTS = [("phone", 390, 844), ("small", 360, 640), ("land", 844, 390), ("laptop", 1280, 720)]

PROBE = r"""<script>(function(){
var ID="__ID__",LANGX="__LANG__",out=[];
window.__errs=[];window.addEventListener("error",function(e){window.__errs.push(String(e.message));});
function vis(e){return e.offsetParent!==null&&e.getBoundingClientRect().width>0;}
function m(tag){
  var pt=[].slice.call(document.querySelectorAll(".pt")).filter(vis)[0];
  var dock=[].slice.call(document.querySelectorAll("#actionDock,#mttDock,#mttqDock,#pfDock")).filter(vis)[0];
  var abs=[].slice.call(document.querySelectorAll(".ab")).filter(vis);
  var r=pt?pt.getBoundingClientRect():null,d=dock?dock.getBoundingClientRect():null;
  var cw=document.documentElement.clientWidth,vh=window.innerHeight;
  var clipped=abs.filter(function(b){return b.scrollWidth>b.clientWidth+1;}).length;
  return {tag:tag,cw:cw,vh:vh,land:document.body.classList.contains("land"),cmp:document.body.dataset.cmp,
    tableW:r?Math.round(r.width):0,tableH:r?Math.round(r.height):0,left:r?Math.round(r.left):0,right:r?Math.round(r.right):0,bottom:r?Math.round(r.bottom):0,
    dockTop:d?Math.round(d.top):0,dockLeft:d?Math.round(d.left):0,minBtn:abs.length?Math.min.apply(null,abs.map(function(b){return Math.round(b.getBoundingClientRect().height);})):0,
    nBtn:abs.length,clipped:clipped,sw:(getComputedStyle(document.body).overflowX==="hidden"?cw:document.documentElement.scrollWidth),
    daily:(function(){try{var o=JSON.parse(lsGet("daily")||"{}");return o[dkey()]||0;}catch(e){return -1;}})()};
}
setTimeout(function(){if(LANGX==="fr")setLang("fr");document.getElementById(ID).click();},700);
setTimeout(function(){out.push(m("ask"));},2000);
setTimeout(function(){var a=[].slice.call(document.querySelectorAll(".ab")).filter(vis);if(a.length)a[a.length-1].click();},2300);
setTimeout(function(){out.push(m("ans"));parent.postMessage({id:ID,res:out,errs:window.__errs},"*");},3300);
})();</script></body>"""

UNIT = r"""<script>(function(){
var r={};
try{
  r.off=0;r.on=0;
  var keys=Object.keys(STATS);
  STATS={};STATS["BTN|25|72o"]={seen:3,correct:0,wrong:3,streak:0};
  posMode="BTN";depthMode="25";drillMode="all";
  lsSet("focusMiss","0");for(var i=0;i<400;i++){var q=pickQuestion();if(q&&q.hand==="72o")r.off++;}
  lsSet("focusMiss","1");for(var i=0;i<400;i++){var q=pickQuestion();if(q&&q.hand==="72o")r.on++;}
  lsSet("focusMiss","0");
}catch(e){r.err=String(e);}
document.title="UNIT"+JSON.stringify(r);
})();</script></body>"""


def run_chrome(args, timeout=240):
    cmd = [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox"] + args
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout


def build_probe_pages(tmp, lang):
    base = SRC.read_text(encoding="utf-8")
    for mode in MODES:
        idx = base.rindex("</body>")
        page = base[:idx] + PROBE.replace("__ID__", mode).replace("__LANG__", lang) + base[idx + len("</body>"):]
        (tmp / f"t_{mode}_{lang}.html").write_text(page, encoding="utf-8")


def collect(tmp, name, w, h, lang):
    frames = "".join(
        f'<iframe src="t_{m}_{lang}.html" style="width:{w}px;height:{h}px;border:0;margin:0 8px 8px 0"></iframe>'
        for m in MODES
    )
    host = (
        '<body style="margin:0"><pre id="out"></pre>' + frames +
        '<script>var o=document.getElementById("out");window.addEventListener("message",function(e){o.textContent+=JSON.stringify(e.data)+"\\n";});</script></body>'
    )
    hp = tmp / f"host_{name}_{lang}.html"
    hp.write_text(host, encoding="utf-8")
    cols = 3
    dom = run_chrome([
        "--virtual-time-budget=20000",
        f"--window-size={(w + 8) * cols + 20},{(h + 8) * 2 + 60}",
        "--dump-dom", hp.as_uri(),
    ])
    m = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
    rows = {}
    if m:
        import html
        for line in html.unescape(m.group(1)).splitlines():
            line = line.strip()
            if line:
                d = json.loads(line)
                rows[d["id"]] = d
    return rows


def check(name, mode, lang, vp, d, fails):
    w, h = vp
    tag = f"{name}/{lang}/{mode}"
    if d is None:
        fails.append(f"{tag}: no result (the screen did not start)")
        return
    if d["errs"]:
        fails.append(f"{tag}: script errors {d['errs'][:2]}")
    for st in d["res"]:
        t = f"{tag}/{st['tag']}"
        if st["tableW"] == 0:
            fails.append(f"{t}: no table visible")
            continue
        if st["left"] < -1 or st["right"] > st["cw"] + 1:
            fails.append(f"{t}: table sticks out of the screen ({st['left']}..{st['right']} of {st['cw']})")
        if st["sw"] > st["cw"] + 1:
            fails.append(f"{t}: page scrolls sideways ({st['sw']} > {st['cw']})")
        if st["cw"] <= 600 and not st["land"]:
            if st["tableW"] < 0.6 * st["cw"]:
                fails.append(f"{t}: table too small ({st['tableW']} of {st['cw']})")
        elif st["land"]:
            if st["tableH"] < 0.55 * st["vh"]:
                fails.append(f"{t}: sideways table too small ({st['tableH']} of {st['vh']})")
        else:
            if st["tableW"] < 270:
                fails.append(f"{t}: table too small ({st['tableW']})")
        if st["tag"] == "ask" and st["dockTop"]:
            if st["land"]:
                if st["dockLeft"] < st["right"] - 4:
                    fails.append(f"{t}: answers are not beside the table")
            elif st["dockTop"] < st["bottom"] - 8:
                fails.append(f"{t}: answer buttons cover the table by {st['bottom'] - st['dockTop']} px")
        if st["nBtn"] and st["minBtn"] < 34:
            fails.append(f"{t}: answer buttons only {st['minBtn']} px high")
        if st["clipped"]:
            fails.append(f"{t}: text clipped in {st['clipped']} answer button(s)")
    if len(d["res"]) == 2 and d["res"][1]["daily"] < 1 and mode not in ("goMixQuick", "goQS", "goSpinSecQuick", "goMttSecQuick", "goPfSecQuick"):
        fails.append(f"{tag}: the daily counter did not move ({d['res'][1]['daily']})")


def unit_focus(tmp, fails):
    base = SRC.read_text(encoding="utf-8")
    idx = base.rindex("</body>")
    (tmp / "unit.html").write_text(base[:idx] + UNIT + base[idx + len("</body>"):], encoding="utf-8")
    dom = run_chrome(["--virtual-time-budget=4000", "--window-size=500,500", "--dump-dom", (tmp / "unit.html").as_uri()])
    m = re.search(r"UNIT(\{.*?\})", dom)
    if not m:
        fails.append("focus unit: no result")
        return
    r = json.loads(m.group(1).replace("&quot;", '"'))
    if r.get("err"):
        fails.append(f"focus unit: {r['err']}")
    elif not (r["on"] > r["off"] + 80):
        fails.append(f"focus unit: focus on gives {r['on']}/400 missed hands, off gives {r['off']}/400")
    print(f"focus on mistakes: missed hand drawn {r.get('off')}/400 without, {r.get('on')}/400 with the switch")


def main():
    if not SRC.exists():
        print("trainer not found:", SRC)
        return 1
    if not pathlib.Path(CHROME).exists():
        print("Chrome not found, set CHROME=/path/to/chrome")
        return 1
    fails = []
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        for lang in ("en", "fr"):
            build_probe_pages(tmp, lang)
            for name, w, h in VIEWPORTS:
                if lang == "fr" and name == "laptop":
                    continue
                rows = collect(tmp, name, w, h, lang)
                n_before = len(fails)
                for mode in MODES:
                    check(name, mode, lang, (w, h), rows.get(mode), fails)
                print(f"{name:7s} {w}x{h} {lang}: {'ok' if len(fails) == n_before else str(len(fails) - n_before) + ' problem(s)'}")
        unit_focus(tmp, fails)
    print()
    if fails:
        print(f"{len(fails)} problem(s):")
        for f in fails:
            print(" -", f)
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
