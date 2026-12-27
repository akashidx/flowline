"""Offline WebView2 selection and F1 regression. Does not run a solver.

python -B -X utf8 tests7/results_transaction72.py ../flowline-check-xu_hjyjf --width 975 --preview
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
dest = Path(tempfile.mkdtemp(dir=ROOT, prefix="result-drafts72-", suffix=".local"))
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
fixture = dict(text=model.decode("utf-8-sig"), meta=out.meta, data=series, lesson=(UI/'S1-synthetic.csv').read_text('utf-8-sig'))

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
    assert set(report["controls"][lang]) == {797,874,891,892}
    assert set(report["windows"][lang]) == {71,145,83}
    assert len(report["exports"][lang]) == 3
    for name, body in report["exports"][lang].items():
        assert name in ("variables.csv", "pairs.csv", "station.txt")
        (dest / (lang + "-" + name)).write_text(body,"utf-8-sig", newline="")
    import csv
    def read_csv(name):
        with (dest / (lang+"-"+name)).open(encoding="utf-8-sig",newline="") as fh:
            return list(csv.reader(fh))
    var = read_csv("variables.csv")
    assert len(var) == 5
    assert var[1][0] == "2024-07-16 08:50:00" and var[-1][0] == "2024-07-16 09:05:00"
    for j, col in enumerate(report["order"][lang],1):
        assert col+" (" in var[0][j] and "(L/s)" in var[0][j], var[0]
        assert [float(r[j]) for r in var[1:]] == series["sub"][col][4][9:13]
    import math
    paired = read_csv("pairs.csv")
    source = list(csv.reader(fixture["lesson"].splitlines()))[1:]
    assert len(paired)==48 and len(source)==47
    for row,true,val in zip(paired[1:],source,series["sub"]["S1"][4],strict=True):
        assert row[0]==true[0] and float(row[1])==val
        if true[1]=="NA":
            assert row[2:]==["",""]
        else:
            assert float(row[2])==float(true[1])
            assert math.isclose(float(row[3]),val-float(true[1]),abs_tol=1e-10)
    print(lang, "47 pairs including gaps, and", 4*(len(var[0])-1), "precise selected values verified")
assert not report["unexpected"]
