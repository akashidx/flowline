"""Check a Flowline checkout. Running the pinned SWMM CLI requires explicit --engine."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).absolute().parent))
from components import ROOT, ENGINE, PIN, manifest, regular, require, verify_file, verify_tree

APP = ROOT / "app"
REFERENCE_SHA = "6a716c2faa8618f386344e943410bdb3afb953b543cd422abfdb76ff3e01a705"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_source():
    require(sys.version_info >= (3, 11), "Use Python 3.11 or newer")
    files = sorted(APP.rglob("*.py")) + [ROOT / "build.py", ROOT / "Flowline.spec"]
    for path in files:
        regular(path)
        compile(path.read_bytes(), str(path), "exec", dont_inherit=True)
    require(PIN in (APP / "main.py").read_text("utf8"), "Unexpected CLI digest in main.py")
    ui = APP / "ui"
    entry = (ui / "index.html").read_text("utf8")
    refs = re.findall(r"<!--file:([\w.-]+)-->", entry)
    require(refs and len(refs) == entry.count("<!--file:"), "Invalid inline UI references")
    for name in refs:
        regular(ui / name)
        require((ui / name).read_text("utf8").strip(), f"Empty UI file: {name}")
    vale = APP / "blender/FoldedVale"
    for line in (vale / "Manifest.sha256").read_text("utf8").splitlines():
        check, file = line.split(None, 1)
        require(file == Path(file).name and ":" not in file, "Invalid example path")
        regular(vale / file)
        require(sha((vale / file).read_bytes()) == check, f"Example differs: {file}. Check Git line endings.")
    ref = ROOT / "reference/comparisons.json"
    regular(ref)
    body = ref.read_bytes().replace(b"\r\n", b"\n")
    require(sha(body) == REFERENCE_SHA, "Unexpected reference/comparisons.json")
    cases = json.loads(body)
    require(len(cases) == 8, "Expected 8 reference examples")
    for file, data in cases.items():
        inp = APP / "examples" / file
        regular(inp)
        require(sha(inp.read_bytes()) == data["input_sha256"], f"Example differs: {file}. Check Git line endings.")
    print(f"Source: {len(files)} Python/spec files, {len(refs)} UI references, FoldedVale and {len(cases)} inputs verified")
    return cases


def check_desktop():
    errors = []
    if os.name != "nt" or struct.calcsize("P") != 8 or sys.version_info[:2] != (3, 11):
        errors.append("Expected 64-bit Windows Python 3.11")
    for row in (ROOT / "requirements.txt").read_text("utf-8-sig").splitlines():
        row = row.partition("#")[0].strip()
        if not row:
            continue
        name, expected = row.split("==")
        try:
            version = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            version = "not installed"
        if version != expected:
            errors.append(f"{name}: {version}, expected {expected}")
    if os.name == "nt":
        windows = Path(os.environ["SystemRoot"])
        for file in ("Fonts/msyh.ttc", "Fonts/msyhbd.ttc", "SysWOW64/vcomp100.dll", "SysWOW64/msvcr100.dll"):
            if not (windows / file).is_file():
                errors.append(f"Windows prerequisite not found: {file}")
    require(not errors, "\n".join(errors))
    sys.path.insert(0, str(APP))
    import main
    import PIL.Image, reportlab.pdfgen.canvas, shapefile, resvg_py, PyInstaller
    html = main.html()
    require("<!--file:" not in html and "<script" in html and "<style" in html, "Incomplete desktop HTML")
    print(f"Desktop: dependencies, resources and main.html() verified ({len(html)} characters).")
    print("No GUI was started. This does not check WebView2 startup or the installer.")


def check_data():
    """Run the real Python readers, independently of pywebview and solver availability."""
    verify_tree(ROOT, manifest())
    sys.path.insert(0, str(APP))
    import rain25, chm_reader, weather, china_soil
    hourly = rain25.lookup(40, 116.25)
    daily = weather.read("grid", "CPC-120.25-30.25")["data"]
    finer = chm_reader.lookup(30.25, 120.25, "2025-07-01", "2025-07-31")
    topsoil = china_soil.lookup(104, 30)
    require(hourly["hours"] == 8760 and hourly["total"] == 1001.8614, "Hourly grid mismatch")
    require(len(daily) == 365 and abs(sum(r[1] for r in daily) - 1619.224474) < 1e-7, "CPC mismatch")
    require(finer["complete"] and abs(finer["total"] - 408.77706174789523) < 1e-7, "CHM_PRE mismatch")
    require(topsoil["available"] and topsoil["depthCm"] == [0, 5], "SoilGrids mismatch")
    print("Data: SHA-256 verified, three precipitation lookups and topsoil lookup passed")


def simulate(cases, parent):
    require(os.name == "nt", "The bundled CLI requires Windows")
    engine = ROOT / ENGINE
    index = manifest()
    verify_file(engine, ENGINE, index[ENGINE])
    require(not any(p.name not in {"notes.txt", "swmm5.exe"} for p in engine.parent.iterdir()),
            "Use an unmodified engine directory without additional binaries")
    parent = Path(os.path.abspath(parent))
    require(parent.is_dir(), "Specify an existing --output directory")
    regular(parent / ".flowline-output-guard", new=True)
    root = Path(tempfile.mkdtemp(prefix="flowline-check-", dir=parent))
    print("Retained evidence:", root, flush=True)
    sys.path.insert(0, str(APP))
    from results import Out
    from scenario import snapshot
    from atlas import Atlas
    system = Path(os.environ["SystemRoot"])
    log = {}
    for file, expected in cases.items():
        wd = root / Path(file).stem
        wd.mkdir()
        data = (APP / "examples" / file).read_bytes()
        require(sha(data) == expected["input_sha256"], f"Input changed: {file}")
        (wd / "model.inp").write_bytes(data)
        verify_file(engine, ENGINE, index[ENGINE])
        env = dict(SystemRoot=str(system), WINDIR=str(system), TEMP=str(wd), TMP=str(wd),
                   PATH=os.pathsep.join(map(str, (system / "System32", system))))
        subprocess.run([str(engine), "model.inp", "model.rpt", "model.out"], cwd=wd, env=env,
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=60, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        report = (wd / "model.rpt").read_text("utf8")
        rpt = sha(report.split("Analysis begun on:")[0].strip().encode("utf8"))
        digest = sha((wd / "model.out").read_bytes())
        require(digest == expected["original_sha256"] == expected["sha256"], f"OUT mismatch: {file}")
        require(rpt == expected["original_report"] == expected["report"], f"RPT mismatch: {file}")
        result = Out(wd / "model.out", encoding="utf8")
        m = result.meta
        require(m["n"] == expected["periods"] and len(m["ids"]["sub"]) == expected["subcatchments"],
                f"Unexpected result dimensions: {file}")
        hydro = result.series("sys", "System", 4)
        require(len(hydro) == m["n"], "Truncated system runoff series")
        log[file] = dict(out=digest, report=rpt, periods=m["n"], flow=m["flow"], runoff_peak=max(hydro))
        if file == "Brookside.inp":
            text = data.decode("utf-8-sig")
            snap = snapshot(text, result, report)
            require(snap["ok"], "Brookside input/results did not match")
            for lang in ("zh", "en"):
                book = Atlas(text, result, report, {"lang":lang, "title":"Brookside"})
                svg = book.page("09-Landscape").svg()
                require(len(ET.fromstring(svg).findall(".//{*}text")) > 10, "Missing map annotations")
                (wd / f"Landscape-{lang}.svg").write_text(svg, encoding="utf8")
        print(file, m["n"], "periods, OUT + RPT match")
    (root / "verification.json").write_text(json.dumps(log, indent=2, allow_nan=False), "utf8")
    print(f"Verified {len(log)} CLI runs and two SVG maps (Chinese and English).")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", action="store_true", help="Verify resources and check the offline data readers")
    parser.add_argument("--engine", action="store_true", help="Run the eight pinned inputs in fresh directories on Windows")
    parser.add_argument("--output", type=Path, default=Path.cwd(), help="Parent for --engine verification evidence")
    parser.add_argument("--desktop", action="store_true", help="Check desktop dependencies, local data and application imports")
    args = parser.parse_args()
    try:
        cases = check_source()
        if args.data or args.desktop:
            check_data()
        if args.desktop:
            check_desktop()
        if args.engine:
            simulate(cases, args.output)
        return 0
    except (OSError, ValueError, ImportError, SyntaxError, subprocess.SubprocessError) as exc:
        print(f"Check failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
