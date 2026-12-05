# STEP (from Onshape) -> GLB for the website.
#
#   python3 step2glb.py in.step out.glb [deflection_mm] [angle_rad]
#
# Keeps Onshape colours, keeps sharp creases between CAD faces, gives metal
# hardware a metal finish, and adds black CAD edge lines (like Onshape's view).
# Needs: pip install cadquery-ocp trimesh numpy
#
# Optional env vars:
#   RECOLOUR=1 KEEP="Sub-assembly name"  turn blue parts red and greys darker,
#                                         except inside the named sub-assemblies
#   EDGES=0                               leave out the edge lines
#   EXCLUDE="Part 1,Part 2"               leave out parts by name
import sys, os, colorsys, re
import numpy as np, trimesh
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ColorType
from OCP.collections import Sequence_TDF_Label as LabelSeq
from OCP.TDF import TDF_Label
from OCP.TDataStd import TDataStd_Name
from OCP.Quantity import Quantity_Color
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.TopExp import TopExp_Explorer, TopExp
from OCP.TopAbs import TopAbs_FACE, TopAbs_EDGE, TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as TopTools_IndexedDataMapOfShapeListOfShape
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GCPnts import GCPnts_TangentialDeflection
from OCP.GeomAbs import GeomAbs_C0
from OCP.TopLoc import TopLoc_Location
from OCP.IFSelect import IFSelect_RetDone

src, out = sys.argv[1], sys.argv[2]
DEFL = float(sys.argv[3]) if len(sys.argv) > 3 else 0.02
ANG = float(sys.argv[4]) if len(sys.argv) > 4 else 0.25
RECOLOUR = os.environ.get("RECOLOUR") == "1"
KEEP = [k for k in os.environ.get("KEEP", "").split(",") if k]
EDGES = os.environ.get("EDGES", "1") != "0"
EXCLUDE = [k for k in os.environ.get("EXCLUDE", "").split(",") if k]  # part names to leave out
METAL_WORDS = re.compile(r"bolt|screw|nut|washer|insert|heatsink|heat sink|nozzle|spacer|magnet|blade|pin|bearing|shaft|rod|spring|threaded|standoff", re.I)

def srgb_to_lin(c): return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
RED = tuple(srgb_to_lin(v / 255) for v in (178, 40, 36))
def recolour(c):
    r, g, b = c
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if b > r + 0.08 and b > g: return RED
    if s < 0.15 and l < 0.9: return (r * 0.25, g * 0.25, b * 0.25)
    return c

doc = TDocStd_Document(TCollection_ExtendedString("doc"))
rd = STEPCAFControl_Reader(); rd.SetColorMode(True); rd.SetNameMode(True)
assert rd.ReadFile(src) == IFSelect_RetDone
rd.Transfer(doc)
st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())

def name_of(l):
    n = TDataStd_Name()
    return n.Get().ToExtString() if l.FindAttribute(TDataStd_Name.GetID_s(), n) else ""
def colour_of(shape, fallback):
    c = Quantity_Color()
    for t in (XCAFDoc_ColorType.XCAFDoc_ColorSurf, XCAFDoc_ColorType.XCAFDoc_ColorGen):
        if ct.GetColor(shape, t, c): return (c.Red(), c.Green(), c.Blue())
    return fallback

groups = {}          # (rgb, metal) -> list of meshes
edge_segs = []       # list of (N,2,3) arrays

def add_part(shape, col, metal, keep):
    BRepMesh_IncrementalMesh(shape, DEFL, False, ANG, True)
    ex = TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        face = TopoDS.Face(ex.Current()); ex.Next()
        fc = colour_of(face, col)
        if RECOLOUR and not keep: fc = recolour(fc)
        loc = TopLoc_Location(); tri = BRep_Tool.Triangulation_s(face, loc)
        if tri is None: continue
        tr = loc.Transformation()
        v = np.array([[p.X(), p.Y(), p.Z()] for p in (tri.Node(i).Transformed(tr) for i in range(1, tri.NbNodes() + 1))])
        f = np.array([tri.Triangle(i).Get() for i in range(1, tri.NbTriangles() + 1)]) - 1
        if face.Orientation() == TopAbs_REVERSED: f = f[:, ::-1]
        m = trimesh.Trimesh(v, f, process=False)
        m.vertex_normals  # smooth inside one CAD face only, so creases stay sharp
        key = (tuple(round(x, 4) for x in fc), metal)
        groups.setdefault(key, []).append(m)
    if not EDGES or metal: return  # no outlines on hardware (threads make thousands of lines)
    # edge lines: skip seams and edges where faces meet smoothly
    emap = TopTools_IndexedDataMapOfShapeListOfShape()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, emap)
    for i in range(1, emap.Extent() + 1):
        edge = TopoDS.Edge(emap.FindKey(i)); faces = list(emap.FindFromIndex(i))
        if BRep_Tool.Degenerated_s(edge): continue
        if len(faces) == 2:
            f1, f2 = TopoDS.Face(faces[0]), TopoDS.Face(faces[1])
            if f1.IsSame(f2): continue  # seam of a cylinder
            try:
                if BRep_Tool.Continuity_s(edge, f1, f2) != GeomAbs_C0: continue
            except Exception:
                pass
        try:
            crv = BRepAdaptor_Curve(edge)
            samp = GCPnts_TangentialDeflection(crv, 0.3, DEFL * 2)
            pts = np.array([[p.X(), p.Y(), p.Z()] for p in (samp.Value(k) for k in range(1, samp.NbPoints() + 1))])
        except Exception:
            continue
        if len(pts) > 1: edge_segs.append(np.stack([pts[:-1], pts[1:]], axis=1))

def walk(label, loc, fallback, keep=False, metal=False):
    if st.IsReference_s(label):
        ref = TDF_Label(); st.GetReferredShape_s(label, ref)
        if name_of(label) in EXCLUDE: return
        nm = name_of(label) + " " + name_of(ref)
        walk_ref(ref, loc * st.GetLocation_s(label), colour_of(st.GetShape_s(label), fallback), keep, metal or bool(METAL_WORDS.search(nm)))
    else:
        walk_ref(label, loc, fallback, keep, metal)

def walk_ref(label, loc, fallback, keep, metal):
    nm = name_of(label)
    if nm in EXCLUDE: return
    keep = keep or nm in KEEP
    metal = metal or bool(METAL_WORDS.search(nm))
    shape = st.GetShape_s(label)
    col = colour_of(shape, fallback)
    if st.IsAssembly_s(label):
        kids = LabelSeq(); st.GetComponents_s(label, kids)
        for i in range(1, kids.Length() + 1):
            walk(kids.Value(i), loc, col, keep, False)
        return
    add_part(shape.Moved(loc), col, metal, keep)

roots = LabelSeq(); st.GetFreeShapes(roots)
for i in range(1, roots.Length() + 1):
    walk(roots.Value(i), TopLoc_Location(), (0.7, 0.72, 0.75))

scene = trimesh.Scene()
for (col, metal), ms in groups.items():
    m = trimesh.util.concatenate(ms)
    mat = trimesh.visual.material.PBRMaterial(
        baseColorFactor=list(col) + [1.0],
        metallicFactor=0.85 if metal else 0.0,
        roughnessFactor=0.32 if metal else 0.42,
        name=("metal" if metal else "plastic"),
    )
    m.visual = trimesh.visual.TextureVisuals(material=mat)
    scene.add_geometry(m)
tris = sum(len(g.faces) for g in scene.geometry.values())
if edge_segs:
    segs = np.concatenate(edge_segs)
    from trimesh.path.entities import Line
    n = len(segs)
    path = trimesh.path.Path3D(
        entities=[Line(np.arange(2 * i, 2 * i + 2)) for i in range(n)],
        vertices=segs.reshape(-1, 3), process=False,
        colors=np.tile([20, 20, 20, 255], (n, 1)))
    scene.add_geometry(path, geom_name="cad_edges")

T = trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]) @ np.diag([0.001, 0.001, 0.001, 1])  # mm->m, Z-up -> Y-up
scene.apply_transform(T)
glb = trimesh.exchange.gltf.export_glb(scene, include_normals=True)
open(out, "wb").write(glb)
print(out, "materials", len(groups), "tris", tris, "edge segments", sum(len(s) for s in edge_segs), "size KB", len(glb) // 1024)
