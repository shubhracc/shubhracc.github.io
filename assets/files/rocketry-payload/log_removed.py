#!/usr/bin/env python3
"""
Log what was removed from an Onshape assembly, for Ansys point masses, and the materials of what is left.

Compares two states of an assembly, BEFORE (everything in) and AFTER (parts
suppressed or deleted), and writes, in the BEFORE assembly's coordinates:

  removed_masses.csv  one row per removed item: mass, centre of mass, position, inertia
  removed_faces.csv   the faces on the parts you KEPT where each item was attached

and, for the parts still in AFTER, in the AFTER assembly's coordinates:

  materials.csv        each part's material, density, stiffness, volume and centroid
  ansys_materials.xml  those materials, to import into Ansys Engineering Data

Read-only: it never changes the Onshape document. Needs Python 3.8+, no packages.

  python log_removed.py                             (asks for the two links)
  python log_removed.py "BEFORE url" "AFTER url"

The URLs are copied from the browser with the assembly tab open. BEFORE is usually
a version saved before you suppressed anything. The script asks for an Onshape API
key (or reads ONSHAPE_ACCESS_KEY and ONSHAPE_SECRET_KEY) and does not save it.

Units: kg, mm, kg.mm^2. Inertia is about the item's own centre of mass, along the
assembly's X/Y/Z axes, as tensor components (Ixy = -sum of m*x*y).
Not covered: a mass typed in by hand on a whole subassembly (overrides on single
parts are used).
"""
import argparse, base64, csv, getpass, hashlib, json, os, re, sys
import urllib.error, urllib.parse, urllib.request
from xml.sax.saxutils import escape

CACHE = ".onshape_cache"
TOL = 2e-5            # m, how exactly a mate point must sit on its face
GAP = 3e-4            # m, clearance allowed between parts that touch (0.3 mm, for 3D prints)
MIN_OVERLAP = 1e-6    # m^2, smallest contact patch (1 mm^2)


# ---------- small vector helpers (lengths in metres, T = 16 numbers, row by row) ----------
def vec(v):
    return [float(v[k]) for k in "xyz"] if isinstance(v, dict) else [float(a) for a in v[:3]]

def dot(a, b): return sum(x * y for x, y in zip(a, b))
def sub(a, b): return [x - y for x, y in zip(a, b)]
def point(T, p): return [dot(T[4*r:4*r+3], p) + T[4*r+3] for r in range(3)]
def turn(T, d): return [dot(T[4*r:4*r+3], d) for r in range(3)]

def turn_tensor(T, I):
    R = [T[0:3], T[4:7], T[8:11]]
    return [[sum(R[i][a] * I[a][b] * R[j][b] for a in range(3) for b in range(3))
             for j in range(3)] for i in range(3)]


# ---------- Onshape ----------
class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_host(newurl)            # never send the key anywhere but Onshape
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def check_host(url):
    u = urllib.parse.urlparse(url)
    if u.scheme != "https" or not (u.hostname or "").endswith(".onshape.com"):
        sys.exit(f"Not an Onshape address: {url}")

class Onshape:
    def __init__(self, base, access, secret):
        check_host(base)
        self.base, self.calls = base, 0
        self.auth = "Basic " + base64.b64encode(f"{access}:{secret}".encode()).decode()
        self.opener = urllib.request.build_opener(Redirects)

    def get(self, path, query, keep):
        """keep=True: this answer can never change, so reuse it on the next run."""
        url = f"{self.base}/api/v10{path}?{urllib.parse.urlencode(query)}"
        file = os.path.join(CACHE, hashlib.sha256(url.encode()).hexdigest() + ".json")
        if keep and os.path.exists(file):
            with open(file, encoding="utf-8") as f:
                return json.load(f)
        req = urllib.request.Request(url, headers={
            "Authorization": self.auth, "Accept": "application/json;charset=UTF-8; qs=0.09"})
        self.calls += 1
        with self.opener.open(req, timeout=120) as r:
            data = json.loads(r.read())
        if keep:
            os.makedirs(CACHE, exist_ok=True)
            with open(file, "w", encoding="utf-8") as f:
                json.dump(data, f)
        return data


def parse_url(url):
    check_host(url)
    m = re.search(r"/documents/(\w+)/([wvm])/(\w+)/e/(\w+)", url)
    if not m:
        sys.exit(f"Can't read this link. Open the assembly tab and copy the whole address:\n  {url}")
    u = urllib.parse.urlparse(url)
    config = urllib.parse.parse_qs(u.query).get("configuration", ["default"])[0]
    return f"https://{u.hostname}", m.groups(), config


class Assembly:
    """The active parts of one assembly state, with their transforms and mates."""
    def __init__(self, api, ids, config):
        did, wvm, wid, eid = ids
        d = api.get(f"/assemblies/d/{did}/{wvm}/{wid}/e/{eid}",
                    {"includeMateFeatures": "true", "includeMateConnectors": "true",
                     "configuration": config}, keep=wvm != "w")
        self.did, self.root = did, d["rootAssembly"]
        self.T = {tuple(o["path"]): o["transform"] for o in self.root["occurrences"]}
        self.subs = {self._key(s): s for s in d.get("subAssemblies", [])}
        self.parts, self.names, self.mates = {}, {}, []
        self._walk((), self.root)

    @staticmethod
    def _key(x):
        return x["documentId"], x.get("documentMicroversion"), x["elementId"], x.get("configuration")

    def _walk(self, prefix, asm):
        for f in asm.get("features") or []:
            data = f.get("featureData") or {}
            ents = data.get("matedEntities") or []
            if f.get("featureType") == "mate" and not f.get("suppressed") and len(ents) == 2:
                ends = [(prefix + tuple(e.get("matedOccurrence") or ()), e["matedCS"]) for e in ents]
                self.mates.append((data.get("name", "mate"), ends))
        for inst in asm["instances"]:
            if "type" not in inst or inst.get("suppressed"):
                continue
            path = prefix + (inst["id"],)
            self.names[path] = inst["name"]
            if inst["type"] == "Assembly":
                if self._key(inst) in self.subs:
                    self._walk(path, self.subs[self._key(inst)])
                else:
                    print(f"WARNING: Onshape sent no contents for subassembly {inst['name']}")
            else:
                self.parts[path] = inst

    def label(self, path):
        return " / ".join(self.names.get(path[:i + 1], "?") for i in range(len(path)))


def part_studio(api, asm, inst, what):
    """massproperties or bodydetails for the Part Studio that a part comes from."""
    if inst.get("documentVersion"):
        wvm, wid = "v", inst["documentVersion"]
    else:
        wvm, wid = "m", inst["documentMicroversion"]
    q = {"configuration": inst.get("configuration", "default")}
    if inst["documentId"] != asm.did:
        q["linkDocumentId"] = asm.did
    where = f"/d/{inst['documentId']}/{wvm}/{wid}/e/{inst['elementId']}"
    part = f"/parts{where}/partid/{urllib.parse.quote(inst['partId'], safe='')}/{what}"
    if what == "materials":
        return api.get(f"/parts{where}", q, keep=True)
    if what == "massproperties":
        q["useMassPropertyOverrides"] = "true"
        if inst.get("isStandardContent"):
            return api.get(part, {**q, "inferMetadataOwner": "true"}, keep=True)
        d = api.get(f"/partstudios{where}/{what}", {**q, "massAsGroup": "false"}, keep=True)
        return d if inst["partId"] in d.get("bodies", {}) else api.get(part, q, keep=True)
    if inst.get("isStandardContent"):
        return api.get(part, q, keep=True)
    return api.get(f"/partstudios{where}/{what}", q, keep=True)


def mass_of(api, asm, inst):
    """mass, COM and inertia about the COM, in the part's own axes. None if no mass."""
    b = part_studio(api, asm, inst, "massproperties").get("bodies", {}).get(inst["partId"])
    if not b or not b.get("hasMass", True) or not b.get("mass") or b["mass"][0] <= 0:
        return None
    # Each list holds the value first, then the low and high ends of its error band.
    i = b["inertia"]
    return b["mass"][0], b["centroid"][:3], [i[0:3], i[3:6], i[6:9]]


def faces_of(api, asm, inst):
    """Flat and cylindrical faces of a part, in the part's own axes."""
    out = []
    for body in part_studio(api, asm, inst, "bodydetails").get("bodies", []):
        if body.get("id") != inst["partId"]:
            continue
        for f in body.get("faces") or []:
            s, box = f.get("surface") or {}, f.get("box")
            kind = str(s.get("type", "")).lower()
            direction = s.get("normal") if kind == "plane" else s.get("axis")
            if kind not in ("plane", "cylinder") or not box or not direction or not s.get("origin"):
                continue
            n = vec(direction)
            if kind == "plane" and f.get("orientation") is False:
                n = [-a for a in n]
            out.append({"kind": kind, "o": vec(s["origin"]), "n": n, "area": f.get("area") or 0,
                        "r": s.get("radius"), "lo": vec(box["minCorner"]), "hi": vec(box["maxCorner"])})
    return out


def face_at(faces, p, z):
    """The face a mate connector (point p, axis z) sits on. Flat faces first."""
    best = None
    for f in faces:
        if abs(dot(f["n"], z)) < 0.9999:
            continue
        d = sub(p, f["o"])
        along = dot(d, f["n"])
        if f["kind"] == "plane":
            hit = abs(along) < TOL
        else:                                     # the mate axis runs down the cylinder
            hit = sum((a - along * b) ** 2 for a, b in zip(d, f["n"])) < TOL ** 2
        hit = hit and all(l - TOL <= a <= h + TOL for l, a, h in zip(f["lo"], p, f["hi"]))
        rank = (f["kind"] != "plane", f["area"])
        if hit and (best is None or rank < best[0]):
            best = (rank, f)
    return best and best[1]


def in_world(f, T):
    corners = [point(T, [x, y, z]) for x in (f["lo"][0], f["hi"][0])
               for y in (f["lo"][1], f["hi"][1]) for z in (f["lo"][2], f["hi"][2])]
    lo = [min(c[i] for c in corners) for i in range(3)]
    hi = [max(c[i] for c in corners) for i in range(3)]
    return {**f, "o": point(T, f["o"]), "n": turn(T, f["n"]), "lo": lo, "hi": hi,
            "mid": [(a + b) / 2 for a, b in zip(lo, hi)]}


def overlap(a, b):
    """Rough contact area of two flat faces that touch (within GAP) and face each other, else 0."""
    if dot(a["n"], b["n"]) > -0.9999 or abs(dot(sub(a["o"], b["o"]), b["n"])) > GAP:
        return 0
    size = sorted(min(x, y) - max(p, q) for x, y, p, q in zip(a["hi"], b["hi"], a["lo"], b["lo"]))
    return size[1] * size[2] if size[0] >= -GAP and size[1] > 0 else 0


# ---------- the comparison ----------
def added_to_both(before, after, kept):
    """Parts inserted separately in each branch get different ids. Pair them up when they
    sit in the same place (within GAP) and are the same part or have the same name."""
    source = lambda i: (i["documentId"], i["elementId"], i["partId"], i.get("configuration"))
    left, pairs = [p for p in after.parts if p not in kept], {}
    for p in before.parts:
        for q in left if p not in kept else ():
            if (all(abs(a - b) < GAP for a, b in zip(before.T[p], after.T[q])) and
                    (source(before.parts[p]) == source(after.parts[q]) or before.label(p) == after.label(q))):
                pairs[p] = q
                left.remove(q)
                break
    return pairs


def find_removed(before, after):
    """{top removed item: [its part paths]} and the kept part paths."""
    kept = {p for p in before.parts if p in after.parts}
    if not kept:                                  # a different tab: ids differ, so use names
        there = {after.label(p) for p in after.parts}
        kept = {p for p in before.parts if before.label(p) in there}
        if not kept:
            sys.exit("These two links have no parts in common. Check that both are the right assembly tab.")
        print("The links are different assemblies, so parts were matched by name. Check the list below.")
        where = {after.label(p): p for p in after.parts}
        match = {p: where[before.label(p)] for p in kept}
    else:
        match = {p: p for p in kept}
        match.update(added_to_both(before, after, kept))
        kept = set(match)
    extra = len(after.parts) - len(set(match.values()))
    if extra:
        print(f"WARNING: {extra} part(s) in AFTER aren't in BEFORE (added, renamed or regrouped).\n"
              "         If one was added to both, its BEFORE copy is listed below as removed. Delete that row.")
    moved = [p for p in kept if any(abs(a - b) > 1e-5
             for a, b in zip(before.T[p], after.T[match[p]]))]
    if moved:
        print(f"WARNING: {len(moved)} kept part(s) moved between BEFORE and AFTER, for example "
              f"{before.label(moved[0])}.\n         Positions below are in the BEFORE assembly.")
    alive = {p[:i] for p in kept for i in range(1, len(p) + 1)}
    groups = {}
    for p in before.parts:
        if p not in kept:
            top = next(p[:i] for i in range(1, len(p) + 1) if p[:i] not in alive)
            groups.setdefault(top, []).append(p)
    return groups, kept, alive


def combine(api, asm, paths):
    """Total mass, COM and inertia of several parts, in assembly axes."""
    items, massless = [], []
    for p in paths:
        m = mass_of(api, asm, asm.parts[p])
        if m is None:
            massless.append(asm.names[p])
            continue
        T = asm.T[p]
        items.append((m[0], point(T, m[1]), turn_tensor(T, m[2])))
    M = sum(i[0] for i in items)
    if not items:
        return 0, None, None, massless
    c = [sum(m * x[k] for m, x, _ in items) / M for k in range(3)]
    I = [[0.0] * 3 for _ in range(3)]
    for m, x, J in items:
        d = sub(x, c)
        for a in range(3):
            for b in range(3):
                I[a][b] += J[a][b] + m * ((dot(d, d) if a == b else 0) - d[a] * d[b])
    return M, c, I, massless


def mounts(api, asm, top, paths, kept, alive, cache):
    """Faces on kept parts where the removed item was attached."""
    def faces(p):
        if p not in cache:
            cache[p] = faces_of(api, asm, asm.parts[p])
        return cache[p]

    def flat(p):
        """Flat faces in assembly axes."""
        if ("flat", p) not in cache:
            cache["flat", p] = [in_world(f, asm.T[p]) for f in faces(p) if f["kind"] == "plane"]
        return cache["flat", p]

    inside = lambda p: p[:len(top)] == top
    rows, chained = [], []
    for name, ends in asm.mates:
        for (mine, _), (host, cs) in (ends, ends[::-1]):
            if not inside(mine) or inside(host):
                continue
            if host and host not in alive:
                chained.append(asm.label(host))
                continue
            T = asm.T.get(host) or [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]
            p, z = vec(cs["origin"]), vec(cs["zAxis"])
            f = face_at(faces(host), p, z) if host in asm.parts else None
            rows.append({"how": f"mate: {name}", "part": asm.label(host) if host else "(assembly origin)",
                         "at": point(T, p), "n": turn(T, z), "face": f and in_world(f, T)})
    if any(r["face"] for r in rows):
        return rows, chained
    # No mate leads to a kept face, so look for faces that touch.
    mine = [f for p in paths for f in flat(p)]
    lo = [min((f["lo"][i] for f in mine), default=0) - GAP for i in range(3)]
    hi = [max((f["hi"][i] for f in mine), default=0) + GAP for i in range(3)]
    near = lambda f: all(f["lo"][i] <= hi[i] and f["hi"][i] >= lo[i] for i in range(3))
    for host in kept if mine else ():
        for w in filter(near, flat(host)):
            area = sum(overlap(m, w) for m in mine)
            if area > MIN_OVERLAP:
                rows.append({"how": "touching faces", "part": asm.label(host), "at": w["mid"],
                             "n": w["n"], "face": w, "touch": area})
    rows.sort(key=lambda r: -r.get("touch", 1e9))
    return rows[:6], chained


def ask_key(which):
    """Read one key without showing it, and say how much arrived."""
    key = os.environ.get(f"ONSHAPE_{which.upper()}_KEY")
    while not key:
        typed = getpass.getpass(f"RIGHT-CLICK to paste your {which} key, then Enter (stays hidden): ")
        # In some Windows terminals Ctrl+V types an invisible character instead of pasting.
        key = "".join(c for c in typed if c.isprintable()).strip(' "')
        if key:
            print(f"  Got {len(key)} characters.")
        else:
            print("  Nothing was pasted. Right-click in this window instead of using Ctrl+V.")
    return key.strip()


def main():
    ap = argparse.ArgumentParser(description="Log parts removed from an Onshape assembly.")
    ap.add_argument("before", nargs="?", help="link to the full assembly (a version is best)")
    ap.add_argument("after", nargs="?", help="link to the simplified assembly")
    a = ap.parse_args()
    a.before = a.before or input("Paste the link to the FULL assembly (main), then Enter:\n").strip(' "')
    a.after = a.after or input("Paste the link to the SIMPLIFIED assembly (branch), then Enter:\n").strip(' "')
    (base, ids1, cfg1), (base2, ids2, cfg2) = parse_url(a.before), parse_url(a.after)
    if base != base2:
        sys.exit("Both links must be on the same Onshape site.")
    api = Onshape(base, ask_key("access"), ask_key("secret"))
    try:
        after = Assembly(api, ids2, cfg2)
        run(api, Assembly(api, ids1, cfg1), after)
        write_materials(api, after)
    except urllib.error.HTTPError as e:
        hint = {401: "The API key was refused. Compare the character counts above with your keys.", 402: "The yearly API call limit is used up.",
                403: "The key can't read this document. Give it read permission.",
                404: "Not found. Are both links assembly tabs?", 429: "Too many calls. Wait a minute."}
        sys.exit(f"Onshape said {e.code}. {hint.get(e.code, '')}\n  {e.url.split('?')[0]}")
    except urllib.error.URLError as e:
        sys.exit(f"Couldn't reach Onshape: {e.reason}")
    print(f"{api.calls} Onshape API calls used.")


def run(api, before, after):
    groups, kept, alive = find_removed(before, after)
    if not groups:
        print("Nothing was removed between these two links.")
        return
    mm = lambda v: [round(x * 1000, 4) for x in v] if v else ["", "", ""]
    unit = lambda v: [round(x, 5) + 0.0 for x in v]
    cache, masses, faces, total = {}, [], [], 0
    for top, paths in groups.items():
        name = before.label(top)
        M, c, I, massless = combine(api, before, paths)
        total += M
        rows, chained = mounts(api, before, top, paths, kept, alive, cache)
        notes = []
        if massless:
            notes.append(f"NO MASS (no material?): {', '.join(sorted(set(massless)))}")
        if not any(r["face"] for r in rows):
            notes.append("no mounting face found, pick it by hand")
        if chained:
            notes.append(f"also mated to removed: {', '.join(sorted(set(chained)))}")
        T = before.T.get(top)
        tensor = [round(I[i][j] * 1e6, 6) for i, j in
                  ((0,0),(1,1),(2,2),(0,1),(1,2),(0,2))] if I else [""] * 6
        masses.append([name, len(paths), round(M, 7), *mm(c),
                       *mm([T[3], T[7], T[11]] if T else None), *tensor, "; ".join(notes)])
        for r in rows:
            f = r["face"]
            faces.append([name, r["part"], r["how"], *mm(r["at"]), *unit(r["n"]), f["kind"] if f else "",
                          *(mm(f["mid"]) if f else mm(None)), round(f["area"] * 1e6, 3) if f else "",
                          round(f["r"] * 1000, 4) if f and f["r"] else ""])
        print(f"  {name}: {M * 1000:.2f} g" + (f"  [{'; '.join(notes)}]" if notes else ""))
    masses.sort(key=lambda r: -r[2])
    write("removed_masses.csv", ["item", "parts", "mass_kg", "com_x_mm", "com_y_mm", "com_z_mm",
          "origin_x_mm", "origin_y_mm", "origin_z_mm", "Ixx_kgmm2", "Iyy_kgmm2", "Izz_kgmm2",
          "Ixy_kgmm2", "Iyz_kgmm2", "Ixz_kgmm2", "notes"], masses)
    write("removed_faces.csv", ["item", "attached_to", "found_by", "x_mm", "y_mm", "z_mm",
          "normal_x", "normal_y", "normal_z", "face_type", "face_mid_x_mm", "face_mid_y_mm",
          "face_mid_z_mm", "face_area_mm2", "radius_mm"], faces)
    print(f"{len(groups)} removed item(s), {total * 1000:.2f} g in total.")


# ---------- materials ----------
# Typical stiffness (GPa) and Poisson's ratio, used only where Onshape gives none.
TYPICAL = [("stainless", 193, 0.29), ("steel", 200, 0.29), ("alumin", 69, 0.33), ("6061", 69, 0.33),
           ("7075", 71.7, 0.33), ("brass", 100, 0.34), ("bronze", 110, 0.34), ("copper", 117, 0.34),
           ("titan", 114, 0.34), ("petg", 2.0, 0.38), ("pla", 2.5, 0.35), ("abs", 2.1, 0.37),
           ("asa", 2.0, 0.37), ("nylon", 1.8, 0.39), ("polycarbonate", 2.35, 0.37), ("acrylic", 3.0, 0.37),
           ("delrin", 2.9, 0.35), ("acetal", 2.9, 0.35), ("g10", 18, 0.13), ("g-10", 18, 0.13), ("fr4", 22, 0.13),
           ("fr-4", 22, 0.13)]
PASCAL = {"pa": 1, "n/m^2": 1, "kpa": 1e3, "mpa": 1e6, "n/mm^2": 1e6, "gpa": 1e9, "psi": 6894.757, "ksi": 6894757}

def stiffness(material):
    """Young's modulus (Pa), Poisson's ratio and where they came from."""
    E = nu = None
    for prop in material.get("properties") or []:
        label = f"{prop.get('displayName') or ''} {prop.get('description') or ''}".lower()
        try:
            value = float(prop.get("value"))
        except (TypeError, ValueError):
            continue
        if "young" in label and value > 0:
            E = value * PASCAL.get(str(prop.get("units") or "Pa").lower().replace(" ", ""), float("nan"))
        elif "poisson" in label and 0 < value < 0.5:
            nu = value
    if E and nu and E == E:
        return E, nu, "Onshape"
    words = re.findall(r"[a-z0-9-]+", material.get("displayName", "").lower())
    for key, gpa, ratio in TYPICAL:
        if any(w == key or (len(key) > 4 and w.startswith(key)) for w in words):
            return gpa * 1e9, ratio, "typical value"
    return None, None, "unknown"


def write_materials(api, asm):
    mats, rows, total = {}, [], 0
    for path, inst in asm.parts.items():
        pid, notes = inst["partId"], []
        try:
            listed = part_studio(api, asm, inst, "materials")
        except urllib.error.HTTPError:
            listed = []
        material = next((p.get("material") for p in listed if p.get("partId") == pid), None) or {}
        b = part_studio(api, asm, inst, "massproperties").get("bodies", {}).get(pid) or {}
        vol = (b.get("volume") or [0])[0]
        mass = b["mass"][0] if b.get("hasMass", True) and b.get("mass") else 0
        total += mass
        name = material.get("displayName") or ("No Onshape material" if not mass else "Mass override")
        E, nu, source = stiffness(material)
        if not material and mass:                 # only a weight, as on a bought-in motor
            E, nu, source = 69e9, 0.33, "guess (aluminum)"
        rho = mass / vol if vol > 0 else 0        # so that Ansys gets exactly Onshape's mass
        label = ""
        if rho <= 0:
            notes.append("no material or mass in Onshape")
        elif not E:
            notes.append("stiffness unknown, pick a material by hand")
        else:
            key = (name, round(rho), E, nu)
            if key not in mats:
                label = "Onshape " + " ".join(re.sub(r"[^\w .+-]", " ", name).split())
                if label in (m[0] for m in mats.values()):
                    label += f" {round(rho)}"     # same material, different effective density
                while label in (m[0] for m in mats.values()):
                    label += "b"
                mats[key] = (label, rho, E, nu)
            label = mats[key][0]
            if source != "Onshape":
                notes.append(f"stiffness is a {source}, not from Onshape")
        c = point(asm.T[path], b["centroid"][:3]) if vol > 0 and b.get("centroid") else None
        rows.append([asm.label(path), name, label, round(mass * 1000, 4), round(rho, 2) or "",
                     round(E / 1e9, 4) if E else "", nu or "", round(vol * 1e9, 4) or "",
                     *([round(x * 1000, 4) for x in c] if c else [""] * 3), "; ".join(notes)])
    rows.sort(key=lambda r: -r[3])
    write("materials.csv", ["part", "onshape_material", "ansys_material", "mass_g", "density_kgm3", "E_GPa",
          "poisson", "volume_mm3", "x_mm", "y_mm", "z_mm", "notes"], rows)
    with open("ansys_materials.xml", "w", encoding="utf-8") as f:
        f.write(matml(mats.values()))
    print(f"Wrote ansys_materials.xml with {len(mats)} material(s).")
    print(f"{len(rows)} part(s) left in AFTER, {total * 1000:.1f} g in total. Heaviest:")
    for r in rows[:8]:
        print(f"  {r[0]}: {r[3]:.1f} g, {r[1]}")
    bad = [r for r in rows if not r[2]]
    if bad:
        print(f"{len(bad)} part(s) need a material by hand:")
        for r in bad:
            print(f"  {r[0]}: {r[-1]}")


def matml(mats):
    """Density and isotropic elasticity in the format Ansys Engineering Data reads."""
    def value(pid, v):
        return (f'<ParameterValue parameter="{pid}" format="float"><Data>{v!r}</Data>'
                '<Qualifier name="Variable Type">Dependent</Qualifier></ParameterValue>')
    body = "".join(
        f"<Material><BulkDetails><Name>{escape(name)}</Name>"
        f'<PropertyData property="pr0"><Data format="string">-</Data>{value("pa0", float(rho))}</PropertyData>'
        '<PropertyData property="pr1"><Data format="string">-</Data><Qualifier name="Behavior">Isotropic</Qualifier>'
        """<Qualifier name="Derive from">Young's Modulus and Poisson's Ratio</Qualifier>"""
        f'{value("pa1", float(E))}{value("pa2", float(nu))}</PropertyData></BulkDetails></Material>\n'
        for name, rho, E, nu in mats)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<EngineeringData version="18.0.0.60" '
            'versiondate="29.08.2016 15:02:00"><Notes>Materials from Onshape</Notes><Materials><MatML_Doc>\n' + body +
            '<Metadata><PropertyDetails id="pr0"><Unitless /><Name>Density</Name></PropertyDetails>'
            '<PropertyDetails id="pr1"><Unitless /><Name>Elasticity</Name></PropertyDetails>'
            '<ParameterDetails id="pa0"><Units><Unit><Name>kg</Name></Unit><Unit power="-3"><Name>m</Name></Unit>'
            '</Units><Name>Density</Name></ParameterDetails><ParameterDetails id="pa1"><Units><Unit><Name>Pa</Name>'
            "</Unit></Units><Name>Young's Modulus</Name></ParameterDetails><ParameterDetails id=\"pa2\"><Unitless />"
            "<Name>Poisson's Ratio</Name></ParameterDetails></Metadata></MatML_Doc></Materials></EngineeringData>\n")


def write(name, header, rows):
    with open(name, "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows([header, *rows])
    print(f"Wrote {name}")


if __name__ == "__main__":
    main()
