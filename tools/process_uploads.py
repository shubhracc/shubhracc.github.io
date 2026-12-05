# Run by the GitHub Action (.github/workflows/cad.yml).
#
#   python tools/process_uploads.py uploads     # turn new uploads into projects
#   python tools/process_uploads.py recolour    # re-render card pictures after a CAD colour change
#
# An upload is a folder uploads/<id>/ holding model.step and meta.json (the admin
# page writes both). For each one this converts the STEP to a web model, ray-traces
# a card picture, adds the project to projects-added.js, and deletes the upload.
import json, os, re, shutil, subprocess, sys, tempfile
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
ADDED = os.path.join(ROOT, "projects-added.js")

def run(*args, env=None):
    print("+", " ".join(args), flush=True)
    subprocess.run(args, check=True, cwd=ROOT, env={**os.environ, **(env or {})})

def load_added():
    txt = open(ADDED).read()
    m = re.search(r"window\.ADDED_PROJECTS\s*=\s*(\[.*\])\s*;", txt, re.S)
    return json.loads(m.group(1)) if m else []

def save_added(items):
    with open(ADDED, "w") as f:
        f.write("// Written automatically by the admin page's upload pipeline. Safe to edit by hand.\n")
        f.write("window.ADDED_PROJECTS = " + json.dumps(items, indent=2, ensure_ascii=False) + ";\n")

def all_projects():
    out = subprocess.run(["node", "-e", "global.window={};require('./projects.js');require('./projects-added.js');"
                          "console.log(JSON.stringify({p:window.PROJECTS,a:window.ADDED_PROJECTS||[]}))"],
                         cwd=ROOT, check=True, capture_output=True, text=True).stdout
    return json.loads(out)

def orbit_args(orbit):
    nums = re.findall(r"-?\d+(?:\.\d+)?", orbit or "35deg 70deg")
    return [nums[0], nums[1]] if len(nums) >= 2 else ["35", "70"]

def render_cover(glb, orbit, out_webp, keep_colours=False):
    tmp = tempfile.mktemp(suffix=".png")
    args = [PY, "tools/render_still.py", glb, tmp, "--orbit", *orbit_args(orbit), "--size", "1200", "--samples", "96"]
    if keep_colours: args.append("--keep-colours")
    run(*args)
    im = Image.open(tmp)
    bb = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    if bb:
        p = 30; x0, y0, x1, y1 = bb
        im = im.crop((max(0, x0 - p), max(0, y0 - p), min(im.width, x1 + p), min(im.height, y1 + p)))
    im.thumbnail((900, 900))
    im.save(os.path.join(ROOT, out_webp), "WEBP", quality=88, method=6)
    os.remove(tmp)

def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48] or "project"

def process_uploads():
    up = os.path.join(ROOT, "uploads")
    if not os.path.isdir(up): print("no uploads"); return
    data = all_projects(); added = load_added()
    taken = {p["id"] for p in data["p"]} | {a.get("id") for a in data["a"] if a.get("id")}
    for name in sorted(os.listdir(up)):
        d = os.path.join(up, name)
        step, metaf = os.path.join(d, "model.step"), os.path.join(d, "meta.json")
        if not (os.path.isfile(step) and os.path.isfile(metaf)): continue
        meta = json.load(open(metaf))
        keep = bool(meta.get("keepColours"))
        orbit = meta.get("orbit") or "35deg 70deg auto"
        base = slug(meta.get("id") or meta.get("title") or name)
        mid = base; n = 2
        while mid in taken or os.path.exists(os.path.join(ROOT, "assets/models", mid + ".glb")):
            mid = f"{base}-{n}"; n += 1
        taken.add(mid)
        glb = f"assets/models/{mid}.glb"
        run(PY, "-I", "tools/step2glb.py", step, glb, "0.06", "0.4")
        media = {"type": "model", "src": glb, "orbit": orbit, "caption": meta.get("caption") or meta.get("title") or ""}
        if keep: media["recolor"] = False
        if meta.get("addTo"):
            added.append({"addTo": meta["addTo"], "media": [media]})
        else:
            cover = f"assets/img/{mid}.webp"
            render_cover(glb, orbit, cover, keep)
            entry = {
                "id": mid, "title": meta.get("title") or mid, "when": meta.get("when", ""), "where": meta.get("where", ""),
                "tags": [t.strip() for t in meta.get("tags", "").split(",") if t.strip()],
                "summary": meta.get("summary", ""),
                "body": [p.strip() for p in re.split(r"\n\s*\n", meta.get("body", "")) if p.strip()],
                "cover": cover, "media": [media],
            }
            if keep: entry["recolor"] = False
            added.insert(0, entry)
        save_added(added)
        shutil.rmtree(d)
        print("added", mid)

def recolour_covers():
    """Re-render card pictures of every project whose card shows one of its own models."""
    data = all_projects()
    for p in data["a"] + data["p"]:
        cover = p.get("cover", "")
        models = [m for m in p.get("media", []) if m.get("type") == "model"]
        if not cover.endswith(".webp") or not models: continue
        if p.get("recolor") is False or models[0].get("recolor") is False: continue
        render_cover(models[0]["src"], p.get("coverOrbit") or models[0].get("orbit"), cover)
        print("re-rendered", cover)

if __name__ == "__main__":
    {"uploads": process_uploads, "recolour": recolour_covers}[sys.argv[1]]()
