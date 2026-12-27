"""Offline WebView2 selection and F1 regression. Does not run a solver.

python -B -X utf8 tests7/results_selection.py ../flowline-check-xu_hjyjf --width 975 --preview
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
APP = ROOT.parent / "app"
UI = APP / "ui"
sys.path.insert(0, str(APP))
from results import Out

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("checks", type=Path)
parser.add_argument("--width", type=int, default=1300)
parser.add_argument("--preview", action="store_true")
args = parser.parse_args()
dest = Path(tempfile.mkdtemp(dir=ROOT, prefix="results-selection-", suffix=".local"))
print("Evidence:", dest, flush=True)
os.environ.update(TMP=str(dest), TEMP=str(dest), TMPDIR=str(dest), WEBVIEW2_USER_DATA_FOLDER=str(dest/"wv"),
                  WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS='--disable-background-networking --disable-sync --disable-component-update --no-first-run --disable-default-apps --host-resolver-rules="MAP * ~NOTFOUND"')
from results_webview import execute

expected = json.loads((APP.parent/"reference/comparisons.json").read_bytes())["Brookside.inp"]
model = (APP/"examples/Brookside.inp").read_bytes()
file = args.checks/"Brookside/model.out"
assert hashlib.sha256(model).hexdigest() == expected["input_sha256"]
assert hashlib.sha256(file.read_bytes()).hexdigest() == expected["sha256"]
out = Out(file)
series = {k: {i: [out.series(k, i, j) for j in range(len(out.meta["vars"][k]))]
              for i in ids} for k, ids in out.meta["ids"].items()}
fixture = dict(text=model.decode("utf-8-sig"), meta=out.meta, data=series)

def read(name):
    return (UI/name).read_text("utf8")

shell = read("index.html").split("<script>")[0]
shell = re.sub(r"<!--file:([^<>]+\.css)-->", lambda m: read(m[1]), shell)
shell += """<script>window.issues=[];
addEventListener("error",e=>{issues.push(e.message+" "+e.lineno);window.execute??=()=>{window.finished={error:issues}}});
addEventListener("unhandledrejection",e=>issues.push(String(e.reason)));</script>"""
scripts = ["icons", "inp", "map", "cartography7", "observations", "results", "analytics7",
           "figures7", "plots7", "pro7", "catalog7", "helpIndex7", "limits7", "helpDesk7", "workspace7", "main"]
for name in scripts:
    shell += "<script>" + read(name+".js") + "</script>"
shell += "<script>window.real=" + json.dumps(fixture, ensure_ascii=False).replace("<","\\u003c") + ";</script>"
shell += "<script>" + Path(__file__).with_suffix(".js").read_text("utf8") + "</script></body></html>"
assert len(shell.encode()) < 2 * 1024**2
proof = dict(model=expected["input_sha256"], out=expected["sha256"],
             scripts={k: hashlib.sha256(read(k+".js").encode()).hexdigest() for k in scripts})
(dest / "proof.json").write_text(json.dumps(proof, indent=2), "utf8")
execute(shell, args, dest)
report = json.loads((dest/"report.json").read_text("utf8"))[-1]
for lang in ("en", "zh"):
    assert {797,798,874,891,892,893,913,914}.issubset(
        item["control"] for item in report["marks"] if item["lang"] == lang)
assert not report["unexpected"]
