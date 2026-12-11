#!/usr/bin/env python3
"""Bake a scan's UV photo texture into colour groups that Onshape can display.

Onshape ignores UV textures on imported meshes, but it does show a solid
appearance colour per part. This script samples the diffuse texture for every
triangle, clusters the triangles into N colours, and writes:

  <out>/<name>_coloured.3mf   one object per colour group, colours embedded
  <out>/<name>_coloured.glb   same groups, as glTF materials
  <out>/<name>_colours.csv    group name, r, g, b (0-255)
  <out>/ScanColours.fs        FeatureScript with the colour table baked in
  <out>/<name>_preview.png    quick front/top render to check the result

Usage:
  python3 bake_scan_colours.py Ps4_Slim.obj tex_u1_v1_diffuse.jpg --colours 16

Needs numpy and Pillow only.
"""
import argparse
import json
import os
import struct
import zipfile

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None


def load_obj(path):
    v, vt, faces_v, faces_t = [], [], [], []
    with open(path) as fh:
        for line in fh:
            if line.startswith("v "):
                v.append([float(x) for x in line.split()[1:4]])
            elif line.startswith("vt "):
                vt.append([float(x) for x in line.split()[1:3]])
            elif line.startswith("f "):
                parts = [p.split("/") for p in line.split()[1:]]
                vi = [int(p[0]) for p in parts]
                ti = [int(p[1]) if len(p) > 1 and p[1] else 0 for p in parts]
                for k in range(1, len(parts) - 1):  # fan-triangulate polygons
                    faces_v.append([vi[0], vi[k], vi[k + 1]])
                    faces_t.append([ti[0], ti[k], ti[k + 1]])
    v, vt = np.array(v), np.array(vt)
    fv, ft = np.array(faces_v), np.array(faces_t)
    fv = np.where(fv < 0, fv + len(v), fv - 1)
    ft = np.where(ft < 0, ft + len(vt), ft - 1)
    return v, vt, fv, ft


def sample_face_colours(vt, ft, tex):
    """Average the texture at 7 points inside each triangle's UV footprint."""
    h, w, _ = tex.shape
    uv = vt[ft]  # (F, 3, 2)
    weights = np.array([[1, 1, 1], [4, 1, 1], [1, 4, 1], [1, 1, 4],
                        [2, 2, 1], [2, 1, 2], [1, 2, 2]], float)
    weights /= weights.sum(1, keepdims=True)
    acc = np.zeros((len(ft), 3))
    for wt in weights:
        p = np.einsum("k,fkd->fd", wt, uv)
        x = np.clip((p[:, 0] % 1.0) * (w - 1), 0, w - 1).astype(int)
        y = np.clip((1.0 - (p[:, 1] % 1.0)) * (h - 1), 0, h - 1).astype(int)
        acc += tex[y, x]
    return acc / len(weights)


def kmeans(x, k, iters=30, seed=0):
    rng = np.random.default_rng(seed)
    # k-means++ seeding
    centres = [x[rng.integers(len(x))]]
    for _ in range(1, k):
        d = np.min(((x[:, None] - np.array(centres)[None]) ** 2).sum(-1), 1)
        centres.append(x[rng.choice(len(x), p=d / d.sum())])
    c = np.array(centres)
    for _ in range(iters):
        lab = np.argmin(((x[:, None] - c[None]) ** 2).sum(-1), 1)
        for j in range(k):
            if np.any(lab == j):
                c[j] = x[lab == j].mean(0)
    return c, lab


def write_3mf(path, groups, verts_mm, fv):
    mats = "".join(
        f'<base name="{g["name"]}" displaycolor="#{g["hex"]}FF"/>' for g in groups)
    objs, items = [], []
    for i, g in enumerate(groups):
        tri = fv[g["faces"]]
        used, inv = np.unique(tri, return_inverse=True)
        inv = inv.reshape(-1, 3)
        vs = "".join(f'<vertex x="{a:.4f}" y="{b:.4f}" z="{c:.4f}"/>' for a, b, c in verts_mm[used])
        ts = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in inv)
        oid = i + 2
        objs.append(f'<object id="{oid}" name="{g["name"]}" type="model" pid="1" pindex="{i}">'
                    f'<mesh><vertices>{vs}</vertices><triangles>{ts}</triangles></mesh></object>')
        items.append(f'<item objectid="{oid}"/>')
    model = ('<?xml version="1.0" encoding="UTF-8"?>'
             '<model unit="millimeter" xml:lang="en-US" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
             f'<resources><basematerials id="1">{mats}</basematerials>{"".join(objs)}</resources>'
             f'<build>{"".join(items)}</build></model>')
    ctypes = ('<?xml version="1.0" encoding="UTF-8"?>'
              '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
              '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
              '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ctypes)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)


def write_glb(path, groups, verts_m, fv):
    bin_chunks, views, accessors, meshes, nodes, materials = [], [], [], [], [], []
    offset = 0

    def add(data, target, comp, count, typ, mn=None, mx=None):
        nonlocal offset
        b = data.tobytes()
        pad = (-len(b)) % 4
        bin_chunks.append(b + b"\0" * pad)
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(b), "target": target})
        offset += len(b) + pad
        acc = {"bufferView": len(views) - 1, "componentType": comp, "count": count, "type": typ}
        if mn is not None:
            acc["min"], acc["max"] = mn, mx
        accessors.append(acc)
        return len(accessors) - 1

    for i, g in enumerate(groups):
        tri = fv[g["faces"]]
        used, inv = np.unique(tri, return_inverse=True)
        pos = verts_m[used].astype(np.float32)
        idx = inv.reshape(-1).astype(np.uint32)
        pa = add(pos, 34962, 5126, len(pos), "VEC3", pos.min(0).tolist(), pos.max(0).tolist())
        ia = add(idx, 34963, 5125, len(idx), "SCALAR")
        r, gg, b = [c / 255 for c in g["rgb"]]
        materials.append({"name": g["name"], "pbrMetallicRoughness": {
            "baseColorFactor": [r, gg, b, 1], "metallicFactor": 0, "roughnessFactor": 1}})
        meshes.append({"name": g["name"], "primitives": [{"attributes": {"POSITION": pa}, "indices": ia, "material": i}]})
        nodes.append({"name": g["name"], "mesh": i})
    blob = b"".join(bin_chunks)
    doc = {"asset": {"version": "2.0", "generator": "bake_scan_colours.py"},
           "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}],
           "nodes": nodes, "meshes": meshes, "materials": materials,
           "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    js = json.dumps(doc).encode()
    js += b" " * ((-len(js)) % 4)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
        fh.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        fh.write(struct.pack("<II", len(blob), 0x004E4942) + blob)


def write_featurescript(path, groups, name):
    rows = ",\n".join(
        f'    ["{g["name"]}", {g["rgb"][0]}, {g["rgb"][1]}, {g["rgb"][2]}]' for g in groups)
    template = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ScanColours.template.fs")).read()
    with open(path, "w") as fh:
        fh.write(template.replace("/*COLOUR_TABLE*/", rows).replace("/*SCAN_NAME*/", name))


def render_preview(path, v, fv, rgb_face):
    views = [("front", [0, 1]), ("top", [0, 2]), ("side", [2, 1])]
    tiles = []
    for _, axes in views:
        depth_axis = ({0, 1, 2} - set(axes)).pop()
        p = v[:, axes]
        p = (p - p.min(0)) / (p.max(0) - p.min(0)).max() * 560 + 20
        img = Image.new("RGB", (600, 600), (40, 40, 40))
        from PIL import ImageDraw
        d = ImageDraw.Draw(img)
        order = np.argsort(v[fv, depth_axis].mean(1))
        for f in order:
            pts = [(p[i, 0], 600 - p[i, 1]) for i in fv[f]]
            d.polygon(pts, fill=tuple(int(c) for c in rgb_face[f]))
        tiles.append(img)
    out = Image.new("RGB", (1800, 600))
    for i, t in enumerate(tiles):
        out.paste(t, (600 * i, 0))
    out.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("obj")
    ap.add_argument("texture")
    ap.add_argument("--colours", type=int, default=16)
    ap.add_argument("--name", default=None)
    ap.add_argument("--out", default=".")
    ap.add_argument("--units", choices=["m", "mm", "cm", "in"], default="m",
                    help="units of the OBJ coordinates (RealityCapture/ModelIO export metres)")
    a = ap.parse_args()
    name = a.name or os.path.splitext(os.path.basename(a.obj))[0]
    os.makedirs(a.out, exist_ok=True)

    v, vt, fv, ft = load_obj(a.obj)
    print(f"{len(v)} vertices, {len(fv)} triangles, {len(vt)} UVs")
    tex = np.asarray(Image.open(a.texture).convert("RGB"), dtype=np.float32)
    face_rgb = sample_face_colours(vt, ft, tex)

    centres, lab = kmeans(face_rgb, a.colours)
    order = np.argsort(centres.sum(1))  # dark to light, stable names
    groups = []
    for n, j in enumerate(order):
        rgb = [int(round(c)) for c in np.clip(centres[j], 0, 255)]
        faces = np.where(lab == j)[0]
        if len(faces) == 0:
            continue
        groups.append({"name": f"{name}_col{n + 1:02d}", "rgb": rgb,
                       "hex": "".join(f"{c:02X}" for c in rgb), "faces": faces})
        print(f"  {groups[-1]['name']}  #{groups[-1]['hex']}  {len(faces)} triangles")

    to_mm = {"m": 1000, "mm": 1, "cm": 10, "in": 25.4}[a.units]
    write_3mf(os.path.join(a.out, f"{name}_coloured.3mf"), groups, v * to_mm, fv)
    write_glb(os.path.join(a.out, f"{name}_coloured.glb"), groups, v * to_mm / 1000, fv)
    with open(os.path.join(a.out, f"{name}_colours.csv"), "w") as fh:
        fh.write("name,r,g,b\n")
        for g in groups:
            fh.write(f"{g['name']},{g['rgb'][0]},{g['rgb'][1]},{g['rgb'][2]}\n")
    write_featurescript(os.path.join(a.out, "ScanColours.fs"), groups, name)
    quant = np.zeros_like(face_rgb)
    for g in groups:
        quant[g["faces"]] = g["rgb"]
    render_preview(os.path.join(a.out, f"{name}_preview.png"), v, fv, quant)
    print("done")


if __name__ == "__main__":
    main()
