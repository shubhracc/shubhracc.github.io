# Run by the GitHub Action (.github/workflows/cad.yml).
#
#   python tools/process_uploads.py uploads     # turn new uploads into projects
#   python tools/process_uploads.py recolour    # re-render card pictures after a CAD colour change
#
# An upload is a folder uploads/<id>/ holding model.step, meta.json and optionally
# files/ (PDFs, pictures, anything else) - the admin page writes them. For each one
# this converts the STEP to a web model, ray-traces a card picture, moves the extra
# files to assets/files/<project>/, adds it all to projects.js, and deletes the upload.
# (Uploads without a STEP file never come here: the admin page commits them directly.)
import json, os, re, shutil, subprocess, sys, tempfile
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
PROJECTS = os.path.join(ROOT, "projects.js")

def run(*args, env=None):
    print("+", " ".join(args), flush=True)
    subprocess.run(args, check=True, cwd=ROOT, env={**os.environ, **(env or {})})

def load_projects():
    txt = open(PROJECTS, encoding="utf-8").read()
    at = [m.start() for m in re.finditer(r"^window\.PROJECTS =", txt, re.M)][-1]
    head, body = txt[:at], txt[at + len("window.PROJECTS ="):]
    body = body.strip()
    if body.endswith(";"): body = body[:-1]
    return head, json.loads(body)

def save_projects(head, items):
    with open(PROJECTS, "w", encoding="utf-8") as f:
        f.write(head + "window.PROJECTS = " + json.dumps(items, indent=2, ensure_ascii=False) + ";\n")

def kind_of(name):
    ext = name.rsplit(".", 1)[-1].lower()
    if ext in ("png", "jpg", "jpeg", "webp", "gif", "avif"): return "image"
    if ext == "pdf": return "pdf"
    if ext in ("mp4", "webm", "mov"): return "video"
    if ext in ("py", "fs", "js", "c", "cpp", "h", "ino", "m", "txt", "csv"): return "code"
    return "file"

def orbit_args(orbit):
    nums = re.findall(r"-?\d+(?:\.\d+)?", orbit or "35deg 70deg")
    return [nums[0], nums[1]] if len(nums) >= 2 else ["35", "70"]

def soften(im, pad=0.16):
    """Crop a transparent render around the object and fade its floor shadow into
    a soft pool, so it sits on any background colour without a box edge."""
    import numpy as np
    A = np.asarray(im.convert("RGBA")).astype(np.float32); alpha = A[..., 3]
    ys, xs = np.nonzero(alpha > 230)
    if not len(xs): return im
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    w, h = x1 - x0, y1 - y0; pd = pad * max(w, h); H, W = alpha.shape
    box = (int(max(0, x0 - pd)), int(max(0, y0 - pd * .6)), int(min(W, x1 + pd)), int(min(H, y1 + pd * 1.1)))
    cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2 + .08 * h, w / 2 * 1.08 + 1, h / 2 * 1.05 + 1
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    t = np.clip((1.22 - np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)) / .4, 0, 1); t = t * t * (3 - 2 * t)
    A[..., 3] = np.where(alpha < 250, alpha * t, alpha)
    A = A[box[1]:box[3], box[0]:box[2]]
    hh, ww = A.shape[:2]; m = .05 * min(hh, ww)
    ey = np.minimum(np.arange(hh), np.arange(hh)[::-1])[:, None]; ex = np.minimum(np.arange(ww), np.arange(ww)[::-1])[None, :]
    d = np.minimum(np.minimum(ex, ey) / m, 1.0); A[..., 3] *= d * d * (3 - 2 * d)
    return Image.fromarray(A.clip(0, 255).astype(np.uint8))

def render_cover(glb, orbit, out_webp, keep_colours=False):
    tmp = tempfile.mktemp(suffix=".png")
    args = [PY, "tools/render_still.py", glb, tmp, "--orbit", *orbit_args(orbit), "--size", "1500", "--samples", "96"]
    if keep_colours: args.append("--keep-colours")
    run(*args)
    im = soften(Image.open(tmp))
    im.thumbnail((1400, 1400))
    im.save(os.path.join(ROOT, out_webp), "WEBP", quality=88, method=6)
    os.remove(tmp)

def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48] or "project"

def process_uploads():
    up = os.path.join(ROOT, "uploads")
    if not os.path.isdir(up): print("no uploads"); return
    head, projects = load_projects()
    taken = {p["id"] for p in projects}
    for name in sorted(os.listdir(up)):
        d = os.path.join(up, name)
        step, metaf = os.path.join(d, "model.step"), os.path.join(d, "meta.json")
        if not (os.path.isfile(step) and os.path.isfile(metaf)): continue
        meta = json.load(open(metaf, encoding="utf-8"))
        keep = bool(meta.get("keepColours"))
        orbit = meta.get("orbit") or "35deg 70deg auto"
        target = next((p for p in projects if p["id"] == meta.get("addTo")), None) if meta.get("addTo") else None
        if target:
            pid = target["id"]; base = slug(meta.get("caption") or pid)
        else:
            base = slug(meta.get("id") or meta.get("title") or name); pid = base; n = 2
            while pid in taken: pid = f"{base}-{n}"; n += 1
            taken.add(pid)
        mid = pid if not target else f"{pid}-{base}"; n = 2; stem = mid
        while os.path.exists(os.path.join(ROOT, "assets/models", mid + ".glb")): mid = f"{stem}-{n}"; n += 1
        glb = f"assets/models/{mid}.glb"
        run(PY, "-I", "tools/step2glb.py", step, glb, "0.06", "0.4")
        media = [{"type": "model", "src": glb, "orbit": orbit, "caption": meta.get("caption") or meta.get("title") or ""}]
        if keep: media[0]["recolor"] = False

        # extra files that came with the upload
        fdir = os.path.join(d, "files")
        captions = {f.get("name"): f.get("caption", "") for f in meta.get("files", [])}
        if os.path.isdir(fdir):
            dest = os.path.join(ROOT, "assets/files", pid); os.makedirs(dest, exist_ok=True)
            for fn in sorted(os.listdir(fdir)):
                # web page types would run code on the site; links could point outside the upload
                if re.search(r"\.(x?html?|xht|shtml|svgz?|xml|xsl|xslt|mht|mhtml)$", fn.strip(), re.I) or os.path.islink(os.path.join(fdir, fn)):
                    print("skipped", repr(fn)); continue
                shutil.move(os.path.join(fdir, fn), os.path.join(dest, fn))
                media.append({"type": kind_of(fn), "src": f"assets/files/{pid}/{fn}", "caption": captions.get(fn, "")})

        if target:
            target.setdefault("media", []).extend(media)
        else:
            cover = f"assets/img/{pid}.webp"
            render_cover(glb, orbit, cover, keep)
            entry = {
                "id": pid, "title": meta.get("title") or pid, "when": meta.get("when", ""), "where": meta.get("where", ""),
                "tags": [t.strip() for t in meta.get("tags", "").split(",") if t.strip()],
                "summary": meta.get("summary", ""),
                "body": [p.strip() for p in re.split(r"\n\s*\n", meta.get("body", "")) if p.strip()],
                "cover": cover, "media": media,
            }
            if keep: entry["recolor"] = False
            projects.insert(0, entry)
        save_projects(head, projects)
        shutil.rmtree(d)
        print("added", pid)

def recolour_covers():
    """Re-render card pictures of every project whose card shows one of its own models."""
    _, projects = load_projects()
    for p in projects:
        cover = p.get("cover", "")
        models = [m for m in p.get("media", []) if m.get("type") == "model"]
        if not cover.endswith(".webp") or not models: continue
        if p.get("recolor") is False or models[0].get("recolor") is False: continue
        render_cover(models[0]["src"], p.get("coverOrbit") or models[0].get("orbit"), cover)
        print("re-rendered", cover)

if __name__ == "__main__":
    {"uploads": process_uploads, "recolour": recolour_covers}[sys.argv[1]]()
